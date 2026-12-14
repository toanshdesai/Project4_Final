"""The rival truck's brain: what it sees, what it can do, and how it learns (DQN).

Reinforcement-learning framing
------------------------------
  environment : one week of icecream.py, playing against another truck
  state  s    : 28 numbers describing this morning (see observe() below).
                It is the same information the human player has on screen.
  action a    : one of 25 = 5 spots x 5 load sizes
  reward      : the rival's own profit that day (in hundreds of dollars)
  Q(s, a)     : the network's estimate of the profit from now to Sunday if the
                rival takes action a this morning and then plays as well as it can
  policy      : usually the action with the highest Q; sometimes a random one,
                to try things (epsilon-greedy)

Why this needs more than "pick today's best spot": a spot that had a truck
yesterday has fewer customers today, so today's choice changes tomorrow's
options, and the other truck is making choices too.

The network is written from scratch in NumPy, like my Rubik's Cube project,
so every step (forward, backprop, update) is visible.
"""

from datetime import timedelta
from pathlib import Path

import numpy as np

import town
from icecream import SPOT_NAMES, CAPACITY, expected_demand

MODEL_DIR = Path(__file__).parent / "models"

# The 5 load sizes, as a multiple of what the forecast says the spot will sell.
# Below 1 is playing safe (less melts if the forecast is too warm); above 1 is
# gambling that the day turns out hotter or busier.
LOADS = [0.5, 0.75, 1.0, 1.25, 1.5]
ACTIONS = len(SPOT_NAMES) * len(LOADS)
STATE_SIZE = 28


def observe(week, forecast_source="model", me="rival"):
    """What a truck knows this morning, as 28 numbers scaled to be roughly 0 to 1."""
    depot = town.RIVAL_DEPOT if me == "rival" else town.DEPOT
    other = "you" if me == "rival" else "rival"
    forecast = week.forecast(forecast_source)
    today, tomorrow = forecast[0], forecast[1] if len(forecast) > 1 else None
    next_day = week.today + timedelta(days=1)

    numbers = []
    numbers += [week.expected(spot, today) / CAPACITY for spot in SPOT_NAMES]                 # what each spot should sell today
    numbers += [expected_demand(spot, next_day, tomorrow) / CAPACITY if tomorrow is not None else 0.0
                for spot in SPOT_NAMES]                                                        # ... and tomorrow, if left alone today
    numbers += [week.drive_cost(spot, depot) / 30 for spot in SPOT_NAMES]                     # what it costs me to get there
    numbers += [float(me in week.sold_yesterday.get(spot, ())) for spot in SPOT_NAMES]        # where I sold yesterday
    numbers += [float(other in week.sold_yesterday.get(spot, ())) for spot in SPOT_NAMES]     # where the other truck sold yesterday
    numbers += [(today - 60) / 30, ((tomorrow if tomorrow is not None else today) - 60) / 30, (7 - week.day_number) / 7]
    return np.array(numbers, dtype=np.float32)


def decode(week, action, forecast_source="model"):
    """Turn an action number into (spot, scoops) for week.play()."""
    spot = SPOT_NAMES[action // len(LOADS)]
    scoops = week.expected(spot, week.forecast(forecast_source)[0]) * LOADS[action % len(LOADS)]
    return spot, int(min(CAPACITY, round(scoops)))


class QNet:
    """Fully-connected network  28 -> 64 -> 64 -> 25  with ReLU, trained by Adam."""

    def __init__(self, sizes=(STATE_SIZE, 64, 64, ACTIONS), seed=0, learning_rate=5e-4):
        rng = np.random.default_rng(seed)
        self.sizes = tuple(sizes)
        self.learning_rate = learning_rate
        self.W = [(rng.standard_normal((a, b)) * np.sqrt(2.0 / a)).astype(np.float32)
                  for a, b in zip(sizes[:-1], sizes[1:])]
        self.b = [np.zeros(b, dtype=np.float32) for b in sizes[1:]]
        # Adam's running averages
        self._m = [np.zeros_like(p) for p in self.W + self.b]
        self._v = [np.zeros_like(p) for p in self.W + self.b]
        self._t = 0

    def forward(self, x, keep=False):
        layers = [x]
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            x = x @ W + b
            if i < len(self.W) - 1:
                x = np.maximum(x, 0)            # ReLU on the hidden layers
            layers.append(x)
        return (x, layers) if keep else x

    def train_step(self, states, actions, targets):
        """Nudge Q(state, action) toward target for a batch. Returns the mean squared error."""
        q, layers = self.forward(states, keep=True)
        rows = np.arange(len(actions))
        error = q[rows, actions] - targets

        # Backprop. Only the output for the action that was taken has an error.
        grad = np.zeros_like(q)
        grad[rows, actions] = 2 * error / len(actions)
        grads_W, grads_b = [], []
        for i in reversed(range(len(self.W))):
            grads_W.insert(0, layers[i].T @ grad)
            grads_b.insert(0, grad.sum(axis=0))
            if i > 0:
                grad = (grad @ self.W[i].T) * (layers[i] > 0)

        # Adam update
        self._t += 1
        for k, (param, g) in enumerate(zip(self.W + self.b, grads_W + grads_b)):
            self._m[k] = 0.9 * self._m[k] + 0.1 * g
            self._v[k] = 0.999 * self._v[k] + 0.001 * g * g
            m_hat = self._m[k] / (1 - 0.9 ** self._t)
            v_hat = self._v[k] / (1 - 0.999 ** self._t)
            param -= self.learning_rate * m_hat / (np.sqrt(v_hat) + 1e-8)
        return float((error ** 2).mean())

    def copy_from(self, other):
        self.W = [w.copy() for w in other.W]
        self.b = [b.copy() for b in other.b]

    def save(self, path):
        np.savez(path, sizes=self.sizes, **{f"W{i}": w for i, w in enumerate(self.W)},
                 **{f"b{i}": b for i, b in enumerate(self.b)})

    @staticmethod
    def load(path):
        data = np.load(path)
        net = QNet(tuple(int(s) for s in data["sizes"]))
        net.W = [data[f"W{i}"] for i in range(len(net.W))]
        net.b = [data[f"b{i}"] for i in range(len(net.b))]
        return net


class Agent:
    """DQN: learn Q from remembered mornings, a random batch at a time."""

    def __init__(self, seed=0, gamma=0.9, memory_size=50_000, batch=64, sync_every=500):
        self.rng = np.random.default_rng(seed)
        self.net = QNet(seed=seed)
        self.target_net = QNet(seed=seed)      # a slow-moving copy, so the targets hold still
        self.target_net.copy_from(self.net)
        self.gamma = gamma                      # how much later days count (0 = only today matters)
        self.batch = batch
        self.sync_every = sync_every
        self.learn_steps = 0
        # Replay memory: one row per morning the rival has lived through.
        self.memory = {"state": np.zeros((memory_size, STATE_SIZE), np.float32), "action": np.zeros(memory_size, int),
                       "reward": np.zeros(memory_size, np.float32), "next": np.zeros((memory_size, STATE_SIZE), np.float32),
                       "over": np.zeros(memory_size, bool)}
        self.memory_size, self.stored = memory_size, 0

    def act(self, state, epsilon=0.0):
        """Best action according to the network, or a random one with probability epsilon."""
        if self.rng.random() < epsilon:
            return int(self.rng.integers(ACTIONS))
        return int(np.argmax(self.net.forward(state[None, :])[0]))

    def remember(self, state, action, reward, next_state, over):
        i = self.stored % self.memory_size      # overwrite the oldest once full
        for key, value in zip(self.memory, (state, action, reward, next_state, over)):
            self.memory[key][i] = value
        self.stored += 1

    def learn(self):
        """One training step on a random batch of remembered mornings."""
        if self.stored < 500:
            return None
        m = self.memory
        pick = self.rng.integers(0, min(self.stored, self.memory_size), size=self.batch)
        # The Q-learning target: today's reward, plus the best the rival could
        # expect from tomorrow morning on (nothing more after Sunday).
        best_next = self.target_net.forward(m["next"][pick]).max(axis=1)
        targets = m["reward"][pick] + self.gamma * best_next * ~m["over"][pick]
        loss = self.net.train_step(m["state"][pick], m["action"][pick], targets)
        self.learn_steps += 1
        if self.learn_steps % self.sync_every == 0:
            self.target_net.copy_from(self.net)
        return loss


def load_rival(name="rival"):
    """A trained rival, or None if train_rival.py hasn't been run yet."""
    path = MODEL_DIR / f"{name}.npz"
    if not path.exists():
        return None
    agent = Agent()
    agent.net = QNet.load(path)
    return agent
