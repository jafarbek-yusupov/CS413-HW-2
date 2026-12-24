# Simulating Real Motor Behavior

*What one classroom robot taught me about making simulated motors behave like real ones.*

---

I thought a DC motor would be one of the easiest parts of my robot to simulate. In theory, its behavior comes down to two short equations: one electrical and one mechanical. For my robot's wheels, I used an even simpler model with three numbers: how speed relates to voltage, how quickly the motor speeds up, and how much voltage it takes to overcome friction (back-EMF constant, time constant and dry-friction term, respectively).

But when I fitted those numbers to my wheel-encoder data, one value made no sense: the model said friction was negative - as if something was pushing the wheel along. So to find out why, I traced the problem through the robot's software, electronics and mechanics. This turned out to be a small example of a bigger challenge in robotics: making a simulated motor behave like a real one.

## Why simulated motors matter

A robot can practice far more in simulation than it can in the real world. However that practice is only useful if the simulation behavior is close enough to the real machine behavior, and when it's not we stumble into a problem famously known as the *reality gap*: a program that works in simulation can fail on hardware; and motors are a big part of that gap [1].

The textbook model of a DC motor is short - apply a voltage, and the motor speeds up until the voltage it generates while spinning (the *back-EMF*) nearly cancels the supply. In steady state, speed is roughly proportional to voltage:

$$\omega \approx \frac{U}{k_e}$$

Here ω is the speed, U is the applied voltage, and kₑ is the motor's back-EMF constant.

That simple relationship is a good starting point, but real motors also have friction, heating, current limits, gearbox play and electronics that may deliver a different voltage than the one our code requests.

Hence the question arises: how do we determine which of these effects matter for a given motor, and how strong they are?

## How simulation replicates real motor behavior

The answer is the four step process called *system identification*.

And each step has its own intricacies:

**1. Design the experiment.** Our goal is to choose an input that makes the motor reveal the dynamics in its behavior that we want to measure. That input is essentially a pattern of commands sent over time, called the *input signal* (or *excitation signal*) [10].

And the choice of the input signal matters, because a motor only unveils its property when the input makes it show. For example: a constant voltage can reveal the motor's eventual speed, yet very little about how quickly it gets there. Thus engineers usually vary the input with voltage steps, square waves, chirps or random signals.

In technical terms, the input needs to be *persistently exciting*: varied enough to reveal each parameter [5].

**2. Record and clean the data.** Record both input (voltage or PWM duty) and output (wheel angle, speed or current), and convert everything to physical units. Encoder readings are noisy, and computing speed and acceleration from them amplifies that noise, so the signals should be filtered. The Kalman filter, the same kind of tool robots use to combine sensor readings when figuring out where they are, can be used for this [5].

**3. Fit the model to the measurements.** Choose a mathematical model structure, then adjust the unknown values until the model's output is as close as possible to the real motor data. A common approach is ordinary least squares, though many other methods exist, ranging from nonlinear least squares to evolutionary search [6].

**4. Check the model on new data.** Test the model on recordings it hasn't seen. This shows whether it has captured the motor's behavior or only learned to match the tests it was given.

I followed these exact steps for the wheel motors of a TRIK robot (a Mabuchi RK-370CA motor with a gearbox) - gave the motors steps of constant power and square, sawtooth and triangle waves, and logged the wheel angle from the encoders; then fitted the simple three-number model from the beginning of this article.

And honestly at first the fit looked reasonable: the back-EMF constant came out close to the value I had calculated from the datasheet (about 0.7 V·s/rad at the wheel), and the motor's time constant came out at about 0.2 s.

Nevertheless the third value, dry friction, was the problem. With the wheels lifted off the ground, the fit wanted it to be negative. Negative friction would imply that the motor gets help from nowhere: the wheel was turning faster than the applied voltage value put into the model could explain.

## Hidden layers between code and wheels

Turns out the problem was not in the motor, it was in the layers between my program and the motor.

![Signal chain from program to wheel](figures/signal_chain.png)
*Figure 1. What happens between `setPower(60)` and the wheel. Diagram: author.*

**Layer 1: software.** My program makes a `setPower(60)` call; the robot's open-source runtime [7] does not send this value straight to the driver, but instead the runtime first passes it through a calibration curve measured for this motor type, so that wheel speed rises roughly in proportion to the requested power. On that curve, the motor already reaches about 64% of its top speed at 20% duty. *Duty* is the share of time the driver connects the battery.

So my program asked for 60% power, and the motor actually received about 19%.

![TRIK power-to-duty map](figures/v9_fig1_map.png)
*Figure 2. Requested power versus the duty cycle the motor actually gets on the TRIK, from the runtime's default configuration. The dotted line is what I assumed at first. Plot: author.*

**Layer 2: electronics.** The driver switches the battery on and off many times per second (*PWM*, pulse-width modulation). During the off part, my data shows that the driver lets the motor float instead of short-circuiting it. Once the current dies out, the motor's terminals show only the voltage the spinning motor generates itself. Thus the average voltage over one cycle is:

$$v = d\,U_b + (1 - d)\,k_e\,\omega$$

Here $d$ is duty cycle, $U_b$ is battery voltage and $k_e$ is back-EMF constant and ω is the wheel speed. At low duty, the average can exceed $d\,U_b$, which explains the negative friction effect we saw in initial results.

But how can we tell the motor floats without measuring its voltage? By watching it coast. When power is cut, a floating motor slows down at a constant rate, because only friction brakes it, meanwhile a short-circuited motor would brake itself exponentially. My coast-down recordings fitted the constant-rate shape about six times better, so we can conclude that our motor floats.

**Layer 3: mechanics.** With the correct input, the dry friction came out positive in every test: about 0.4 V with the wheels lifted and 0.7–0.8 V with the robot on the floor, where its weight presses on the wheels.

## Good fit can still hide a bad assumption

With the original input, the model estimated a time constant of 0.2 s. After correcting the input, the estimate dropped to about 0.05 s. The first model had made the motor look four times slower to compensate for the voltage it wasn't actually receiving.

And this is how deceptive a good fit can be: its parameters can quietly absorb a wrong assumption. It may match the experiments it was tuned on, then fail when the input changes. Testing on data the model hasn't seen helps reveal that problem.

The corrected model's wheel-angle error on new test signals was 0.23–0.79 rad, while two runs of the real motor differed by 0.78–1.38 rad. The prediction errors were now roughly on the same scale as the variation between repeated experiments.

## How researchers are tackling the same problem

The problems I ran into with a small robot show up in current robotics research too:

- **Simulators are adding richer motor models.** MuJoCo's DC motor model, added in version 3.7.0 (April 2026), can represent current limits, winding inductance, temperature-dependent resistance, cogging torque and LuGre friction [2, 3]. LuGre models friction as tiny elastic bristles that bend before they slip. The documentation maps many of its parameters to typical datasheet values, giving engineers a starting point.
- **Motor identification can work with less hardware.** Kovalev and colleagues fit actuator models "from encoder motion alone" - without torque sensors or access to the motor controller's internals [8]. On data set aside for testing, their position error fell from 14.20 to 7.54 milliradians. A walking policy trained with the refined model travelled 46% farther on the real robot and drifted 75% less in rotation.
- **Low-speed behavior deserves special attention.** Kara and Eker found that adding friction and dead-zone terms barely changed the average error of a DC motor model: 19.65 rpm versus 21.48 rpm. But the additions greatly improved accuracy near zero speed, where the motor changes direction [9].

## Limits and open problems

**Parameters are not constant.** A motor's parameters can change with temperature and vary from one unit to another. Copper resistance rises by about 0.4% per degree Celsius, so a warm motor can produce less torque than a cold one [2]. And even motors of the same model can differ: one study found that the manufacturer's torque-constant specification covered variation of about ±18% [4]. A model fitted to one motor or temperature may not describe another very well.

**Friction is hard to simulate.** Detailed friction models like LuGre are so stiff that a simple simulator becomes unstable, so MuJoCo had to solve them in a special way [2].

**The hidden layers stay hidden.** My robot's calibration curve was visible only because its runtime is open source, and I still assumed the robot uses the default configuration. On commercial robots, firmware and driver behavior are often closed. Methods like Kovalev's work around this by treating the whole drive as a black box. But a black box can bend its parameters just as my simple model did. Testing on held-out data is the only protection.

**The real world adds coupling.** On the floor, my model was less accurate, because the two driven wheels are linked through the robot's body, which turns and lets the wheels slip.

## Looking Ahead

Now that we see how nuanced the behavior of a simple DC motor gets, I expect that within 3–5 years manufacturers will publish an identified motor model alongside the datasheet.

Additionally, encoder-only methods like Kovalev's [8] could also automate identification: if they become fast and cheap enough, robots could identify their own motors, the way they calibrate a gyroscope at startup, and repeat it as the motors warm up or wear out.

Finally, I think the hidden layers deserve much more attention, as in my case one calibration table hidden in software was enough to make a good-looking model wrong.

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
9. T. Kara, İ. Eker, "Nonlinear modeling and identification of a DC motor for bidirectional operation with real time experiments," *Energy Conversion and Management* 45, 2004. https://doi.org/10.1016/j.enconman.2003.08.005
10. Z. Kollár, "Excitation Signals for Identification of Dynamic Systems," SciEngineer, 5 December 2022. https://sciengineer.com/excitation-signals-for-identification-of-dynamic-systems/
