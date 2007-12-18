#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

import os
from setuptools import setup, find_packages
import sys

sys.path.append(os.path.join('doc', 'common'))
try:
    from doctools import build_doc, test_doc
except ImportError:
    build_doc = test_doc = None

setup(
    name = 'Webapp',
    version = '0.1',
    packages = find_packages(exclude=['*.tests']),
    include_package_data = True,
    namespace_packages = ['webparts'],
    test_suite = 'webapp.tests.suite',
    author = 'Edgewall Software',
    author_email = 'info@edgewall.org',
    license = 'BSD',
    url = 'http://webapp.edgewall.org/',
    download_url = 'http://webapp.edgewall.org/wiki/Download',
    zip_safe = False,

    install_requires = [
        'Babel>=0.9.1',
        'Genshi>=0.4.4',
        'Paste>=1.4',
        'setuptools>=0.6c1'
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
