from setuptools import setup, find_packages

setup(
    name="greenqueue",
    version="0.1.0",
    author="Srivatsa Kumar",
    description="Carbon-aware task scheduler for LLM workloads",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    url="https://github.com/GanugapatiSaiSowmya/greenqueue",
    packages=find_packages(),
    python_requires=">=3.11",
    install_requires=[
        "requests",
        "python-dotenv",
        "flask",
        "schedule",
    ],
)