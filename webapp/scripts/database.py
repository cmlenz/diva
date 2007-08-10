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
import sys

import elixir

from webapp import app
from webapp.database import db, Version
from webapp.scripts import AbstractWebappCommand

__all__ = []
__docformat__ = 'restructuredtext en'

_SCRIPT_TEMPLATE = """# Database upgrade %d

from webapp.database import db

def upgrade():
    pass

def downgrade():
    pass
"""

def _get_file(name):
    return os.path.join(app.package, 'db', name)

def _import(path):
    dirname, filename = os.path.split(path)
    filename, ext = os.path.splitext(filename)
    sys.path.append(dirname)
    module = __import__(filename)
    del sys.path[-1]
    return module

def _index():
    retval = []
    for filename in os.listdir(os.path.join(app.package, 'db')):
        if os.path.splitext(filename)[-1] != '.py':
            continue
        try:
            version = int(filename.split('_')[0])
        except ValueError:
            continue
        retval.append((version, filename))
    return retval


class CreateTablesCommand(AbstractWebappCommand):

    summary = 'Create database tables'
    usage = 'CONFIG_FILE'
    max_args = 2

    def execute(self):
        tables = []
        for metadata in elixir.metadatas:
            for table in metadata.table_iterator():
                if not table.exists():
                    tables.append(table.name)
        for tablename in sorted(tables):
            print 'Creating table %r' % tablename
        elixir.create_all()


class AddMigrationCommand(AbstractWebappCommand):

    summary = 'Add new database migration script'
    usage = 'CONFIG_FILE NAME'
    min_args = max_args = 2

    def execute(self, name):
        nextnum = Version.current + 1
        filename = '%03d_%s.py' % (nextnum, name)
        fileobj = open(_get_file(filename), 'w')
        try:
            fileobj.write(_SCRIPT_TEMPLATE % nextnum)
        finally:
            fileobj.close()
        print 'Created migration script %s' % filename
        return 0


class UpgradeCommand(AbstractWebappCommand):

    summary = 'Upgrade database to newer version'
    usage = 'CONFIG_FILE [VERSION]'
    max_args = 2

    def execute(self, target=None):
        txn = db.create_transaction()
        try:
            current = Version.current
            for version, filename in _index():
                if version > current:
                    if target is not None and version > target:
                        break
                    print 'Applying migration %s' % filename
                    module = _import(_get_file(filename))
                    func = getattr(module, 'upgrade', None)
                    if not func:
                        print 'No upgrade script available'
                        break
                    func()
                    Version.increment()
            txn.commit()
        except:
            txn.rollback()
            raise


class DowngradeCommand(AbstractWebappCommand):

    summary = 'Downgrade database to previous version'
    usage = 'CONFIG_FILE [VERSION]'
    max_args = 2

    def execute(self, target=None):
        txn = db.create_transaction()
        try:
            current = Version.current
            for version, filename in _index():
                if version <= current:
                    if target is not None and version < target:
                        break
                    print 'Reverting migration %s' % filename
                    module = _import(_get_file(filename))
                    func = getattr(module, 'downgrade', None)
                    if not func:
                        print 'No downgrade script available'
                        break
                    func()
                    Version.decrement()
            db.flush()
            txn.commit()
        except:
            txn.rollback()
            raise
