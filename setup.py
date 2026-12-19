from setuptools import find_packages, setup

with open("requirements.txt") as f:
    install_requires = f.read().strip().split("\n")

with open("README.md", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="whatsapp_gateway",
    version="1.3.2",
    description="Create Frappe/ERPNext records by sending WhatsApp messages (text + voice). AGPL-3.0.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="Crenov Solution",
    author_email="support@crenovso.com",
    url="https://github.com/crenovso/frappe-wa-gateway",
    project_urls={
        "Documentation": "https://github.com/crenovso/frappe-wa-gateway#readme",
        "Source": "https://github.com/crenovso/frappe-wa-gateway",
        "Tracker": "https://github.com/crenovso/frappe-wa-gateway/issues",
    },
    license="AGPL-3.0-or-later",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires,
    classifiers=[
        "License :: OSI Approved :: GNU Affero General Public License v3 or later (AGPLv3+)",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: POSIX :: Linux",
        "Intended Audience :: Developers",
        "Topic :: Communications :: Chat",
    ],
    python_requires=">=3.10",
)
