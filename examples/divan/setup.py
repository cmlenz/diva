#!/usr/bin/env python
# -*- coding: utf-8 -*-

from setuptools import find_packages, setup

setup(
    name = 'Divan',
    version = '0.1',
    author = 'Christopher Lenz',
    author_email = 'cmlenz@gmx.de',
    license = 'BSD',
    url = 'http://code.cmlenz.net/diva/wiki/Divan',

    packages = find_packages(exclude=['*.tests']),
    include_package_data = True,
    test_suite = 'divan.tests.suite',
    zip_safe = False,

    install_requires = [
        'CouchDB>=0.7.0',
        'Diva',
        'python-openid',
    ]
)
