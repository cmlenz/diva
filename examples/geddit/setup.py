#!/usr/bin/env python
# -*- coding: utf-8 -*-

from setuptools import setup

setup(
    name = 'Geddit',
    version = '1.0',
    packages = ['geddit'],
    include_package_data = True,
    zip_safe = False,

    setup_requires = ['Babel'],
    install_requires = ['CouchDB', 'Webapp'],

    message_extractors = {
        'geddit': [
            ('**.py', 'python', None),
            ('**/static/**.js', 'javascript', None),
            ('**/templates/**.html', 'genshi', None),
            ('**/templates/**.txt', 'genshi', {
                'template_class': 'genshi.template:TextTemplate'
            }),
        ],
    }
)
