from disp import *
# wormhole panel as deployed: model + ItemDisplays.setScreenPanel, camera yaw 0 (looking +Z), d = 1
fr, to = np.array([-16, 8, -5.5]), np.array([32, 8, 21.5]); org = np.array([8, 8, 8])
uv = (16, 16, 0, 0)
d = 1.0
L = qmat((0.27059805, 0.27059805, -0.65328148, 0.65328148)); R = qmat((-0.06930858, -0.06930858, 0.70370187, 0.70370187))
S = np.diag([4.51183835 * d, 1.68049809 * d, 0.89746045 * d]); T = np.array([0, 0, -d])
orient = roty(np.radians(180))   # CENTER billboard, camera yaw 0 pitch 0: rotationYXZ(-rad*(0-180), 0, 0)
M = orient @ (L @ S @ R) @ roty(np.pi); t = orient @ T
def world(u, v):  # texture coords 0..16 -> model x,z by the uv rectangle
    x = fr[0] + (u - uv[0]) / (uv[2] - uv[0]) * (to[0] - fr[0])
    z = fr[2] + (v - uv[1]) / (uv[3] - uv[1]) * (to[2] - fr[2])
    p = elem_rot_x(np.array([x, 8.0, z]), -22.5, org)
    return M @ (p / 16 - 0.5) + t
for name, (u, v) in {'tex top-left': (0, 0), 'tex top-right': (16, 0), 'tex bottom-left': (0, 16), 'centre': (8, 8)}.items():
    print('%-16s' % name, np.round(world(u, v), 3))
n = np.linalg.inv(M).T @ np.array([0, 1, 0]); print('light normal', np.round(n / np.linalg.norm(n), 3), 'brightness', light(n))
print('camera looks +Z; screen right = -X, up = +Y')
