# Simulating Real Motor Behavior

*What one classroom robot taught me about making simulated motors behave like real ones.*

---

A DC motor seems like the simplest part of a robot, especially when you are just getting into robotics. On paper it is two short equations, one electrical and one mechanical. The version I used for my robot comes down to just three numbers: how fast the motor spins for a given voltage, how quickly it gets up to speed, and how much voltage friction eats before the wheel moves at all.

So I recorded my robot's wheels, let a computer find the three numbers that best reproduced the recordings, and got a model that matched the data nicely. Except one number was impossible. Friction came out negative, as if something invisible were pushing the wheel.

Tracking down that minus sign took me through the robot's software, its electronics and its mechanics. It also turned out to be a small version of a problem that many robotics teams now work on: how to make a simulated motor behave like a real one.

## Why simulated motors matter

Modern robots learn a lot in simulation before they move in the real world. A walking policy can try millions of steps in a simulator in the time a real robot takes a few hundred, and nobody has to repair a fallen robot. The catch is the *reality gap*: a controller that works in simulation can fail on hardware, because the simulated world is not quite the real one.

Motors are a big part of that gap. A study of a gear-driven humanoid robot puts it plainly: "the characteristics of actuators in legged robots have a considerable influence on sim-to-real transfer" [1]. An *actuator* is whatever makes a joint move, usually an electric motor with a gearbox and a driver circuit.

The textbook model of a DC motor is short. Apply a voltage, and the motor speeds up until the voltage it generates while spinning (the *back-EMF*) nearly cancels the supply. In steady state, speed is roughly proportional to voltage:

$$\omega \approx \frac{u}{k_e}$$

Here ω is the speed, u is the applied voltage, and kₑ is the motor's back-EMF constant. Simulators have long used models close to this. Real motors add friction that holds them still at low power, heating that weakens them, current limits, gearbox play and electronics that do not deliver the voltage you think they do. In April 2026, the MuJoCo physics simulator, widely used in robot learning, added a dedicated DC motor model that covers many of these effects [2, 3].

## How engineers copy a motor into a simulator

The process is called *system identification*. In plain words: measure what the real thing does, write down a model with a few unknown numbers, and choose the numbers so the model reproduces the measurements [4]. It has three steps.

**1. Excite the motor.** You need an input that reveals every parameter. A constant voltage tells you nothing about inertia, because the motor never accelerates once it reaches steady speed. That is why engineers use steps, square waves, chirps or random sequences. The technical term is a *persistently exciting* input [5].

**2. Fit the model.** *Fitting* means adjusting the unknown numbers until the model's output matches the recording as closely as possible, much like drawing the best straight line through a cloud of points. The usual method is least squares. Speed and acceleration are often noisy, so some teams estimate them with a Kalman filter, the same tool robots use to fuse sensors for localization [5]. A recent review lists many fitting methods for permanent-magnet DC motors, from classic least squares to evolutionary search [6].

**3. Test on data the model has never seen.** This step is the one that matters most, and the next part of my story shows why.

I followed these steps for the wheel motors of a TRIK educational robot (a Mabuchi RK-370CA motor with a gearbox). I gave the motors steps of constant power and square, sawtooth and triangle waves, and logged the wheel angle from the encoders. Then I fitted the simple three-number model from the beginning of this article.

The fit looked reasonable. The back-EMF constant came out close to the value I had calculated from the datasheet (about 0.7 V·s/rad at the wheel), and the motor's time constant came out at about 0.2 s. The time constant is how quickly the motor reaches its final speed.

The third number, *dry friction*, was the problem. With the wheels lifted off the ground, the fit wanted it to be negative. Negative friction would mean the motor gets help from nowhere: the wheel was turning faster than the voltage I fed into the model could explain.

## The hidden layers between your code and the wheel

The fix was not in the motor. It was in the layers between my program and the motor.

![Signal chain from program to wheel](figures/signal_chain.png)
*Figure 1. What happens between `setPower(60)` and the wheel. Diagram: author.*

**Layer 1: software.** My program called `setPower(60)`. In the robot's open-source runtime [7], this value is not sent to the motor driver. The runtime first passes it through a calibration curve measured for this motor type, so that wheel speed rises roughly in proportion to the requested power. On that curve, the motor already reaches about 64% of its top speed at 20% duty. Duty is the share of time the driver connects the battery. My program asked for 60% power. The motor received about 19%. My model had been assuming 60% the whole time.

![TRIK power-to-duty map](figures/v9_fig1_map.png)
*Figure 2. Requested power versus the duty cycle the motor actually gets on the TRIK, from the runtime's default configuration. The dotted line is what I assumed at first. Plot: author.*

**Layer 2: electronics.** The driver switches the battery on and off many times per second (*PWM*, pulse-width modulation). During the off part, my data shows that the driver lets the motor float instead of short-circuiting it. Once the current dies out, the motor's terminals show only the voltage the spinning motor generates itself. The average voltage over one cycle is then:

$$v = d \, U_b + (1 - d) \, k_e \, \omega$$

Here d is the duty cycle and U_b is the battery voltage. In words: battery voltage while switched on, the motor's own back-EMF while switched off. At low duty this is much more than d·U_b, which explains the "negative friction".

How can you tell the motor floats without measuring its voltage? Watch it coast. When power is cut, a floating motor slows down at a constant rate, because only friction brakes it. A short-circuited motor would brake itself exponentially. My coast-down recordings fitted the constant-rate shape about six times better.

**Layer 3: mechanics.** With the correct input, the dry friction came out positive in every test: about 0.4 V with the wheels lifted and 0.7–0.8 V with the robot on the floor, where its weight presses on the wheels.

## A model can fit and still be wrong

The motor's time constant changed too. With the wrong input, the best fit was 0.2 s. With the correct input, it was about 0.05 s, four times faster. The simple model had matched my data by pretending the motor was slow, to make up for the voltage it was not seeing.

This is the real lesson. A model with a wrong assumption can still fit the data, because its parameters quietly bend to hide the error. Put such a model in a simulator, and it reproduces the experiments it was fitted on but fails on anything new. The corrected model, tested on signals it had not been fitted on, predicted the lifted wheel's angle within 0.23–0.79 rad. That is below the 0.78–1.38 rad difference between two identical runs of the real motor. The model is now about as consistent as the motor itself.

## Where this is used now

These ideas now appear in research on full-size robots.

- **Simulators now include detailed motor models.** MuJoCo's DC motor actuator, added in version 3.7.0 (April 2026), can model current limits, winding inductance, temperature-dependent resistance, cogging torque and the LuGre friction model [2, 3]. LuGre treats the contact between surfaces as tiny elastic bristles that bend before they slip. The documentation maps most parameters to typical datasheet entries, so engineers can start from the motor's specifications.
- **Identification needs less hardware.** Kovalev and colleagues fit actuator models "from encoder motion alone", without torque sensors or access to the motor controller's internals, by differentiating through the simulator [8]. On held-out data, the position error fell from 14.20 to 7.54 milliradians. A walking policy trained with the refined model travelled 46% farther and drifted 75% less in rotation on the real robot. An earlier version of the approach used MuJoCo's differentiable backend, MuJoCo XLA [9].
- **Low speed is where it counts.** More than twenty years ago, Kara and Eker showed that adding friction and dead-zone terms barely changed the average error of a DC motor model (19.65 against 21.48 rpm) but greatly improved it near zero speed, where the motor changes direction [10]. Walking and grasping robots spend much of their time near zero speed.

## Limits and open problems

**Parameters are not constant.** Copper resistance rises by about 0.4% per degree Celsius, so a warm motor is weaker than a cold one [2]. Cheap motors also vary from unit to unit: in one study of the same motor model, the specifications gave its torque constant only within ±18% [4].

**Friction is hard to simulate.** In the LuGre model the bristles are very stiff. With a simple integration method, the simulator becomes unstable unless it takes steps of about a microsecond, so MuJoCo had to solve these equations in a special way [2].

**The hidden layers stay hidden.** My robot's calibration curve was visible only because its runtime is open source, and I still assumed the robot uses the default configuration. On commercial robots, firmware and driver behavior are often closed. Methods like Kovalev's work around this by treating the whole drive as a black box. But a black box can bend its parameters just as my simple model did. Testing on held-out data is the only protection.

**The real world adds coupling.** On the floor, my model was less accurate, because the two wheels are linked through the robot's body, which turns and lets the wheels slip.

## What comes next

I expect motor models to become as standard as robot geometry in simulation over the next three to five years. A robot's description file already lists link lengths and masses. I think it will also carry an identified actuator model, ideally published by the manufacturer like a datasheet.

I also think the least visible layers will get the most attention: driver electronics and firmware. My own error came neither from physics nor from a poor fitting method. It came from one calibration table in software. Whoever builds a simulator of a robot is really building a simulator of the whole chain, from a line of code to a turning wheel.

---

## Sources

1. S. Masuda, K. Takahashi, "Sim-to-Real Transfer of Compliant Bipedal Locomotion on Torque Sensor-Less Gear-Driven Humanoid," arXiv:2204.03897, 2022 (v4 2023). https://arxiv.org/abs/2204.03897
2. Google DeepMind, "MuJoCo DC Motor Model" (technical note). https://mujoco.readthedocs.io/en/latest/_static/dcmotor.pdf
3. MuJoCo changelog, version 3.7.0 (14 April 2026). https://mujoco.readthedocs.io/en/3.7.0/changelog.html
4. W. Wu, "DC Motor Parameter Identification Using Speed Step Responses," *Modelling and Simulation in Engineering*, 2012. https://doi.org/10.1155/2012/189757
5. S. S. Saab, R. Abi Kaed-Bey, "Parameter Identification of a DC Motor: An Experimental Approach," IEEE ICECS, 2001.
6. M. F. Fazdi, P.-W. Hsueh, "Parameters Identification of a Permanent Magnet DC Motor: A Review," *Electronics* 12(12), 2559, 2023. https://doi.org/10.3390/electronics12122559
7. trikRuntime source code, `trikControl/src/powerMotor.cpp` and `configs/kernel-4.14/system-config.xml`. https://github.com/trikset/trikRuntime
8. V. Kovalev, E. Chaikovskaia, E. Davydenko, R. Gorbachev, "Trajectory-based actuator identification via differentiable simulation," arXiv:2604.10351, 2026. https://arxiv.org/abs/2604.10351
9. V. Kovalev et al., "Achieving Precise and Reliable Locomotion with Differentiable Simulation-Based System Identification," IROS 2025, arXiv:2508.04696. https://arxiv.org/abs/2508.04696
10. T. Kara, İ. Eker, "Nonlinear modeling and identification of a DC motor for bidirectional operation with real time experiments," *Energy Conversion and Management* 45, 2004. https://doi.org/10.1016/j.enconman.2003.08.005
