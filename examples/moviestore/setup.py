#!/usr/bin/env python
# -*- coding: utf-8 -*-

from setuptools import setup, find_packages

setup(
    name = 'Moviestore',
    version = '1.0',
    packages = find_packages(exclude=['tests']),
    include_package_data = True,
    zip_safe = False,

    install_requires = ['Webapp', 'WebappAdmin'],
    setup_requires = ['Babel'],
    tests_require = ['nose'],
    test_suite = 'nose.collector',

    message_extractors = {
        'moviestore': [
            ('**.py', 'python', None),
            ('**/templates/**.html', 'genshi', None),
            ('**/templates/**.txt', 'genshi', {
                'template_class': 'genshi.template:TextTemplate'
            }),
        ],
    }
)
