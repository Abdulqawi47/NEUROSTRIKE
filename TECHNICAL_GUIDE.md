# NEUROSTRIKE — AI project guide

## Abstract
NEUROSTRIKE is a standalone, real-time air hockey game. The opponent NOVA
combines deterministic physics, predictive control, opponent modelling,
adaptive intensity, and an online multi-armed bandit. The project is designed
to be explainable and lightweight, without an external LLM or pretrained
neural network.

## Architecture

```
Mouse input -> Player striker -----+
                                   |
                           Physics engine (240 Hz)
                                   |
                            Puck state + score
                                   |
                    Trajectory / agent decisions
                                   |
                      AI striker motor commands
                                   |
                       Events + learning rewards
                                   |
                          Persistent JSON memory

Pygame renderer reads the game and agent state for HUD, animation and sound.
```

### 1. Physics
The engine divides each second into 240 fixed simulation steps. Puck and
mallet positions are 2D vectors; velocity is measured in pixels/second. Puck
motion applies exponential drag and maximum speed. Walls reflect the normal
velocity component and apply restitution. Goals are openings in the end rails,
with circular posts. The mallets are speed-limited kinematic bodies constrained
to their own halves. Puck collision response uses relative velocity along the
contact normal:

```
relative_normal_velocity = (puck_velocity - striker_velocity) dot normal
if relative_normal_velocity < 0:
    puck_velocity -= (1 + restitution) * relative_normal_velocity * normal
```

### 2. Predictive control
A naive bot chases the puck. NOVA projects the incoming puck toward a
defensive intercept line. If the current puck is (px, py), velocity is (vx, vy),
and the intercept line is y = d:

```
t = (d - py) / vy
x_unfolded = px + vx * t
span = right_wall - left_wall
x_intercept = left_wall + span - abs((x_unfolded - left_wall) mod (2*span) - span)
```

Folding the unfolded ray models repeated side-wall rebounds. This is a fast
geometric approximation: friction and restitution alter time and can make
multi-bounce predictions approximate. The agent updates repeatedly rather
than blindly following one prediction.

### 3. Decision policy
The agent periodically selects one of four modes:
- READY: reset to a neutral position during serve.
- INTERCEPT: predict the contact point of an approaching puck and attempt to
  redirect it toward the selected aim.
- ATTACK: approach a slow puck on the AI side from behind before striking.
- GUARD: defend the center, position using puck location and observed shot lanes.

Banks aim at a virtual, mirrored goal so that a rail rebound can return the
puck toward the real target. These are intended aims, not guaranteed outcomes.

### 4. Opponent modelling and adaptive intensity
The agent observes distinct player shots travelling toward its side. It
projects them into three bins (left, center, right), and updates an exponential
moving average of shot speed. The bin distribution biases guard position and the
learned pace changes defensive depth. Laplace pseudocounts avoid division by
zero in an empty model; the HUD displays actual observed counts.

Intensity increases as the number of observed shots grows, with a bounded
correction based on player wins versus AI wins. Intensity affects speed,
reaction time and aim noise.

### 5. Reward-based learning
A multi-armed bandit is a small reinforcement-style learning problem where
the agent selects an action and observes a reward. NOVA maintains five
strategy arms: direct left, direct right, bank left, bank right, center.

It first explores any untried arms. Thereafter, it uses Upper Confidence Bound
selection (UCB1-style):

```
score(i) = average_reward(i) + 0.7 * sqrt(log(total_attempts) / attempts(i))
```

Higher average rewards favor successful arms; the exploration term encourages
trying less-used arms. A shot is credited at the next opposing contact or goal:

- 1.00 if the agent scores
- 0.12 if the opponent contacts the shot
- 0.00 if the agent concedes instead

An attempt is associated with the chosen shot aim when NOVA sends the puck toward
the player. A return may deviate from the intended aim due to physics, limited
reaction speed and imperfect shot setup. This simplified attribution is not
a deep reinforcement learning model. It learns aggregate strategy reward,
not an optimal policy for the full continuous state.

### 6. Persistent learning
The profile stores strategy attempt counts and reward totals, observed shot
lanes and speed, interceptions and match history. JSON is written atomically
through a temporary file and recovered to defaults if unreadable. Practice
freezes the model. No player name, API credentials or network communication
are involved.

## Tests and evidence
Automated unit and dummy-display smoke tests were run on Linux with Python
3.12 and pygame-ce 2.5.8:

- Repeated wall reflection and line-intercept calculation
- Side rail bounce, mouth scoring and end rail collision
- Striker half and boundary confinement
- Moving-striker impulse and puck maximum speed
- Persistent memory round-trip and invalid JSON recovery
- UCB exploration and exploitation on simulated rewards
- Practice mode leaving persistent memory unchanged
- Match-to-seven state and learning in a simulated match
- Menu, match, pause, resume, result, data and reset screen rendering

All 12 tests passed. The Windows x64 runtime and native launcher were packaged
and inspected in the Linux development environment. A physical Windows GUI
test was not possible here. Balance and user experience should be tuned
after playing on the intended laptop.

## Viva: likely questions
- **Why use AI instead of a random opponent?** Predictive positioning and
  online strategy adaptation provide measurable decision-making and memory.
- **Which AI methods did you use?** Geometric trajectory prediction, a
  state-based decision policy, opponent modelling, and a UCB-style bandit.
- **Is this machine learning?** Yes, the strategy selector learns reward
  estimates and the opponent model updates statistical estimates online.
  It is not a neural or deep-learning agent.
- **Why not train a neural network?** This smaller method is inspectable,
  responsive and efficient on an ordinary CPU.
- **Does the agent cheat?** It reads the simulated puck state, as a game bot
  must, but does not read future inputs or teleport. Both strikers follow
  bounded movement and their half-rink constraints.
- **How do you demonstrate learning?** Compare before/after shot counts,
  lane distribution and strategy attempts/rewards; show the saved JSON.
  Increasing intensity alone is not evidence of better match outcomes.
- **What could be improved?** Contextual bandits, reward shaping calibrated
  with human matches, better collision prediction, self-play training,
  learned continuous-control policies and configurable skill settings.

## External libraries and upstream materials
- Python 3.12.10 embedded distribution: https://www.python.org/downloads/release/python-31210/
- pygame-ce 2.5.8: https://pypi.org/project/pygame-ce/2.5.8/
- Pygame CE source: https://github.com/pygame-community/pygame-ce
- DejaVu fonts: https://dejavu-fonts.github.io/
- UCB background: Peter Auer, Nicolò Cesa-Bianchi, Paul Fischer (2002),
  *Finite-time Analysis of the Multiarmed Bandit Problem*.

All third-party binaries are separate from the original game code.
