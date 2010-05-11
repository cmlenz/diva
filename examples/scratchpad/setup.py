#!/usr/bin/env python
# -*- coding: utf-8 -*-

from setuptools import find_packages, setup

setup(
    name = 'Scratchpad',
    version = '0.1',
    author = 'Christopher Lenz',
    author_email = 'cmlenz@gmx.de',
    license = 'BSD',
    url = 'http://code.cmlenz.net/diva/wiki/Scratchpad',

    packages = find_packages(exclude=['*.tests']),
    include_package_data = True,
    zip_safe = False,

    install_requires = [
        'CouchDB>=0.7.0',
        'Diva',
        'Pygments>=0.6.0'
    ]
)
