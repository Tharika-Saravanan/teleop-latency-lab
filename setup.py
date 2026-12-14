from glob import glob

from setuptools import setup

package_name = "teleop_latency_lab"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Tharika Saravanan",
    maintainer_email="stharika33@gmail.com",
    description="Teleoperation demo with a simulated network link and latency measurement.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "operator_station = teleop_latency_lab.operator_node:main",
            "link_sim = teleop_latency_lab.link_sim_node:main",
            "robot_agent = teleop_latency_lab.robot_agent_node:main",
            "report = teleop_latency_lab.report:main",
        ],
    },
)
