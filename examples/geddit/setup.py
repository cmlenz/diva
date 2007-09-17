from setuptools import setup

setup(
    name = 'Geddit',
    version = '1.0',
    packages = ['geddit'],
    include_package_data = True,
    zip_safe = False,

    install_requires = ['CouchDB', 'Webapp']
)
