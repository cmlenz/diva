#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import os
from setuptools import setup, find_packages
import sys

sys.path.append(os.path.join('docs', 'common'))
try:
    from doctools import build_doc, test_doc
except ImportError:
    build_doc = test_doc = None

setup(
    name = 'Webapp',
    version = '0.1',
    packages = find_packages(exclude=['*.tests']),
    include_package_data = True,
    test_suite = 'webapp.tests.suite',
    author = 'Christopher Lenz',
    author_email = 'cmlenz@gmx.de',
    license = 'BSD',
    url = 'http://dev.cmlenz.net/webapp/',
    download_url = 'http://dev.cmlenz.net/webapp/wiki/Download',
    zip_safe = False,

    install_requires = [
        'Babel>=0.9.1',
        'Genshi>=0.4.4',
        'Paste>=1.4',
        'setuptools>=0.6c1',
        'WebOb>=0.9'
    ],
    setup_requires = ['Babel'],

    entry_points = """
    [paste.app_factory]
    main = webapp.core:Application.create
    """,

    message_extractors = {
        'webapp': [
            ('scripts/templates/**.*', 'ignore', None),
            ('**.py', 'python', None),
            ('**/templates/**.html', 'genshi', None),
            ('**/templates/**.txt', 'genshi', {
                'template_class': 'genshi.template:TextTemplate'
            }),
        ],
    },

    cmdclass = {'build_doc': build_doc, 'test_doc': test_doc}
)
