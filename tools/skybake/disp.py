"""Vanilla item-display pipeline (26.1.2): world = orient * T*L*S*R * rotY(180) * (model/16 - 0.5).
UP face uv convention under test: texture (u,v) <-> model point (x=u, z=v) before the element rotation."""
import numpy as np
# How far the pack's wall model leans (degrees; the same number is in BakedSky.java). Vanilla lights it as facing up at any
# lean; Sodium measures the real direction in steps of 1/127, so it must be too small for that to notice.
TILT = 0.2
def qmat(q):  # (x,y,z,w)
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def roty(a): c, s = np.cos(a), np.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def rotx(a): c, s = np.cos(a), np.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def elem_rot_x(p, deg, origin):  # FaceBakery: angle-axis about +X around origin
    return rotx(np.radians(deg)) @ (p - origin) + origin
L1 = np.array([0.2, 1, -0.7]); L1 /= np.linalg.norm(L1)
L2 = np.array([-0.2, 1, 0.7]); L2 /= np.linalg.norm(L2)
def light(n): n = n / np.linalg.norm(n); return min(1, (max(0, L1 @ n) + max(0, L2 @ n)) * 0.6 + 0.4)
