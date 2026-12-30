"""Drop a free bow onto a fixed violin and list what touches.

    python examples/compose_scene.py
"""
import mujoco

import orchestra_menagerie as om

# The violin comes first because its solver settings are the stricter ones.
scene = om.get("violin").spec()
scene.delete(scene.joint("root"))  # Hold the violin still.
frame = scene.worldbody.add_frame(pos=[.29, .22, .027])
scene.attach(om.get("violin_bow").spec(), prefix="bow/", frame=frame)

model = scene.compile()
data = mujoco.MjData(model)
while not data.ncon:
    mujoco.mj_step(model, data)

for contact in data.contact:
    geom = model.geom(max(contact.geom)).name
    string = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_FLEX, max(contact.flex))
    print(f"{1000*data.time:.1f} ms: {geom} touches {string}")
