"""Counterweight trebuchet physics (2D, in the machine's own plane) for Lodestone.

Three degrees of freedom: arm angle theta, hinged counterweight angle phi, sling angle psi. Solved from the
Lagrangian numerically (mass matrix from Jacobians, its derivatives by finite differences), RK4, with the stone
sliding in the trough on a stiff contact until it lifts. The stone is released when its velocity points
`release_deg` above horizontal TOWARD THE TARGET (the machine's -x axis), so the throw always goes forward.
After release the empty pouch keeps swinging on its ropes (light mass, damped), and the stone flies ballistically.

Conventions (machine frame, metres, before any scene scale):
  x: along the machine, the target is at -x.  z: up.  pivot at (0, H).
  theta: arm angle; positive = long arm down on the +x side (cocked).  tip = (L1 cos t, H - L1 sin t)
  phi: counterweight hanger angle from straight down (absolute).       box = short + Lh (sin p, -cos p)
  psi: sling angle from straight down (absolute).                      stone = tip + Ls (sin s, -cos s)
Run standalone (any Python with numpy) for a check: python trebsim.py
"""
import math
import numpy as np

G = 9.81


class Treb:
    def __init__(self, H=6.0, L1=9.0, L2=2.6, Lh=2.0, Ls=4.2, M=8000.0, m=140.0, m_arm=1500.0,
                 r_stone=0.4, release_deg=42.0):
        self.H, self.L1, self.L2, self.Lh, self.Ls = H, L1, L2, Lh, Ls
        self.M, self.m, self.ma = M, m, m_arm
        Ltot = L1 + L2; self.c_arm = (L1 - L2) / 2
        self.I_arm = m_arm * (L1 ** 3 + L2 ** 3) / (3 * Ltot) - m_arm * self.c_arm ** 2  # about its own centre
        self.zg = r_stone  # stone centre height while it sits in the trough
        self.release_deg = release_deg

    # ---- kinematics
    def parts(self, q, stone_m):
        t, p, s = q; H, L1, L2, Lh, Ls = self.H, self.L1, self.L2, self.Lh, self.Ls
        tip = np.array([L1 * math.cos(t), H - L1 * math.sin(t)])
        short = np.array([-L2 * math.cos(t), H + L2 * math.sin(t)])
        box = short + Lh * np.array([math.sin(p), -math.cos(p)])
        stone = tip + Ls * np.array([math.sin(s), -math.cos(s)])
        armc = np.array([self.c_arm * math.cos(t), H - self.c_arm * math.sin(t)])
        return dict(tip=tip, short=short, box=box, stone=stone, armc=armc), [(self.ma, "armc"), (self.M, "box"), (stone_m, "stone")]

    def jac(self, q, name, stone_m, eps=1e-6):
        J = np.zeros((2, 3))
        for k in range(3):
            dq = np.zeros(3); dq[k] = eps
            J[:, k] = (self.parts(q + dq, stone_m)[0][name] - self.parts(q - dq, stone_m)[0][name]) / (2 * eps)
        return J

    def mass(self, q, stone_m):
        Mm = np.zeros((3, 3)); _, masses = self.parts(q, stone_m)
        for mm, n in masses:
            J = self.jac(q, n, stone_m); Mm += mm * J.T @ J
        Mm[0, 0] += self.I_arm
        return Mm

    def accel(self, q, qd, stone_m, contact, damp_s=0.0):
        Mm = self.mass(q, stone_m); eps = 1e-5
        dM = [(self.mass(q + e, stone_m) - self.mass(q - e, stone_m)) / (2 * eps) for e in np.eye(3) * eps]
        Mdot = sum(dM[k] * qd[k] for k in range(3))
        dT = np.array([0.5 * qd @ dM[k] @ qd for k in range(3)])
        P, masses = self.parts(q, stone_m)
        Q = np.zeros(3)
        for mm, n in masses:
            Q += self.jac(q, n, stone_m).T @ np.array([0.0, -mm * G])
        if contact:  # stone in the trough: stiff floor + sliding friction
            Js = self.jac(q, "stone", stone_m); v = Js @ qd; z = P["stone"][1]
            if z < self.zg:
                fz = 4e6 * (self.zg - z) - 6e4 * v[1]; fz = max(fz, 0.0)
                fx = -0.3 * fz * math.tanh(v[0] / 0.05)
                Q += Js.T @ np.array([fx, fz])
        Q[2] -= damp_s * qd[2]
        if damp_s: Q[0] -= 9e4 * qd[0]; Q[1] -= 4e3 * (qd[1] - qd[0])  # after the throw: arm buffer and hanger friction settle it
        return np.linalg.solve(Mm, Q - Mdot @ qd + dT)

    # ---- the throw
    def cocked(self):
        t0 = math.asin((self.H - (self.zg - 0.05)) / self.L1)  # tip just above the trough
        tipz = self.H - self.L1 * math.sin(t0)
        c = max(-1.0, min(1.0, (tipz - self.zg) / self.Ls))
        s0 = -math.acos(c)  # sling laid in the trough toward the target (-x)
        return np.array([t0, 0.0, s0])

    def run(self, T=6.0, dt=2e-4, every=1 / 240):
        """Simulate from cocked. Returns dict of arrays sampled every `every` s and the release state."""
        q = self.cocked(); qd = np.zeros(3); t = 0.0; released = None; out = []; nxt = 0.0; armed = False
        stone_m = self.m
        while t < T:
            if t >= nxt - 1e-12:
                P, _ = self.parts(q, stone_m)
                out.append((t, *q, *P["tip"], *P["short"], *P["box"], *P["stone"])); nxt += every
            contact = released is None
            damp = 0.0 if released is None else 400.0
            f = lambda qq, vv: self.accel(qq, vv, stone_m, contact, damp)
            a1 = f(q, qd); k1q, k1v = qd, a1
            a2 = f(q + 0.5 * dt * k1q, qd + 0.5 * dt * k1v); k2q, k2v = qd + 0.5 * dt * k1v, a2
            a3 = f(q + 0.5 * dt * k2q, qd + 0.5 * dt * k2v); k3q, k3v = qd + 0.5 * dt * k2v, a3
            a4 = f(q + dt * k3q, qd + dt * k3v); k4q, k4v = qd + dt * k3v, a4
            q = q + dt / 6 * (k1q + 2 * k2q + 2 * k3q + k4q); qd = qd + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v); t += dt
            if released is None:
                P, _ = self.parts(q, stone_m); v = self.jac(q, "stone", stone_m) @ qd
                ang = math.degrees(math.atan2(v[1], -v[0]))
                if ang > self.release_deg + 15 and P["stone"][1] > self.H * 0.5: armed = True
                if armed and v[0] < 0 and 0 < ang <= self.release_deg:  # the sling has swung the stone forward to the release angle
                    released = dict(t=t, pos=P["stone"].copy(), vel=v.copy(), q=q.copy())
                    stone_m = 6.0  # the empty pouch keeps swinging
        A = np.array(out)
        keys = ["t", "theta", "phi", "psi", "tipx", "tipz", "shx", "shz", "boxx", "boxz", "stx", "stz"]
        res = {k: A[:, i] for i, k in enumerate(keys)}
        res["release"] = released; res["every"] = every
        return res


def flight(release, t, z_floor=0.0):
    """Stone position (machine frame) at time t after the start, following the real ballistic arc after release."""
    if release is None or t < release["t"]: return None
    u = t - release["t"]; p = release["pos"] + release["vel"] * u + np.array([0, -0.5 * G * u * u])
    return p


def range_to(release, z_target):
    """Horizontal distance (toward -x, from the pivot) where the stone comes down to height z_target, and the time."""
    p0, v0 = release["pos"], release["vel"]
    a, b, c = -0.5 * G, v0[1], p0[1] - z_target
    u = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    x = p0[0] + v0[0] * u
    return -x, release["t"] + u


def stats(release):
    v = release["vel"]; sp = float(np.hypot(*v)); ang = math.degrees(math.atan2(v[1], -v[0]))
    apex = release["pos"][1] + v[1] ** 2 / (2 * G); rng, tf = range_to(release, 0.0)
    return dict(speed=sp, angle=ang, apex=apex, range=rng, hang=tf - release["t"])


if __name__ == "__main__":
    tr = Treb(); r = tr.run(T=4.0)
    rel = r["release"]; print("release", None if rel is None else (round(rel["t"], 3), rel["pos"].round(2), rel["vel"].round(2)))
    if rel: print({k: round(v, 1) for k, v in stats(rel).items()})
    i = np.argmin(np.abs(r["t"] - (rel["t"] if rel else 1)))
    print("theta at release", round(math.degrees(r["theta"][i]), 1), "min stone z before release", round(r["stz"][:i].min(), 2))
