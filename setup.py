from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="reflex-agent",
    version="0.1.0",
    author="Veya Noir",
    author_email="theveyanoir@gmail.com",
    description="Reflexive self-improvement system for AI agents — log failures, analyze root causes, apply behavioral improvements.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/veyanoir/reflex",
    project_urls={
        "Bug Tracker": "https://github.com/veyanoir/reflex/issues",
        "Documentation": "https://veyanoir.ai/reflex",
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    packages=find_packages(exclude=["demo*", "tests*"]),
    py_modules=["reflex_cli"],
    python_requires=">=3.11",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "reflex=reflex_cli:cli",
        ],
    },
    include_package_data=True,
)
