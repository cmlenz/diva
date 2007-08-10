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
        'Babel>=0.8',
        'Elixir>0.3',
        'Genshi>=0.4.1dev-r563',
        'PasteScript>=1.3.5',
        'setuptools>=0.6c5'
    ],
    setup_requires = ['Babel'],
    extras_require = {
        'Migrations': ['migrate>=0.2.2']
    },

    entry_points = """
    [paste.app_factory]
    main = webapp.core:Application

    [paste.paster_command]
    create-tables = webapp.scripts.database:CreateTablesCommand
    add-migration = webapp.scripts.database:AddMigrationCommand[Migrations]
    downgrade = webapp.scripts.database:DowngradeCommand[Migrations]
    upgrade = webapp.scripts.database:UpgradeCommand[Migrations]
    add-permission = webapp.scripts.security:AddPermissionCommand
    add-role = webapp.scripts.security:AddRoleCommand
    add-user = webapp.scripts.security:AddUserCommand
    change-role = webapp.scripts.security:ChangeRoleCommand
    change-user = webapp.scripts.security:ChangeUserCommand
    list-permissions = webapp.scripts.security:ListPermissionsCommand
    list-roles = webapp.scripts.security:ListRolesCommand
    list-users = webapp.scripts.security:ListUsersCommand
    remove-permission = webapp.scripts.security:RemovePermissionCommand
    remove-role = webapp.scripts.security:RemoveRoleCommand
    remove-user = webapp.scripts.security:RemoveUserCommand
    purge-sessions = webapp.scripts.session:PurgeSessionsCommand
    console = webapp.scripts.console:ConsoleCommand

    [paste.paster_create_template]
    webapp = webapp.scripts.templates:WebappTemplate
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
