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

from getpass import getpass
import sys

from webapp.database import db
from webapp.scripts import AbstractWebappCommand
from webapp.security import User, Role, Permission

__all__ = []
__docformat__ = 'restructuredtext en'


class AddPermissionCommand(AbstractWebappCommand):

    summary = 'Add role to database'
    usage = 'CONFIG_FILE PERMISSION_NAME'
    min_args = max_args = 2

    def execute(self, name):
        if Permission.get_by(name=name):
            print>>sys.stderr, 'Permission already exists!'
            return -1
        perm = Permission(name=name)
        print 'Permission added'
        db.flush()
        return 0


class AddRoleCommand(AbstractWebappCommand):

    summary = 'Add role to database'
    usage = 'CONFIG_FILE ROLE_NAME'
    min_args = max_args = 2

    def execute(self, name):
        if Role.get_by(name=name):
            print>>sys.stderr, 'Role already exists!'
            return -1
        role = Role(name=name)
        print 'Role added'
        db.flush()
        return 0


class AddUserCommand(AbstractWebappCommand):

    summary = 'Add user to database'
    usage = 'CONFIG_FILE USER_NAME'
    min_args = max_args = 2

    def execute(self, username):
        if User.get_by(login=username):
            print>>sys.stderr, 'User already exists!'
            return -1
        user = User(login=username)
        while 1:
            password1 = getpass('Password: ')
            password2 = getpass('Confirm: ')
            if password2 == password1:
                break
            print "Passwords don't match!"
        user.set_password(password1)
        db.flush()
        print 'User added'
        return 0


class ChangeRoleCommand(AbstractWebappCommand):

    summary = 'Modify a role in the database'
    usage = 'CONFIG_FILE ROLE_NAME PERM_NAME1 [PERM_NAME2 ...]'
    min_args = 2
    max_args = None

    def execute(self, name, *perms):
        role = Role.get_by(name=name)
        if not role:
            print>>sys.stderr, 'No such role!'
            return -1
        for perm_name in perms:
            perm = Permission.get_by(name=perm_name)
            if not perm:
                print>>sys.stderr, 'No permission named %r!' % perm_name
                return -1
            role.permissions.append(perm)
            print 'Added permission %r to role' % perm_name
        db.flush()
        return 0


class ChangeUserCommand(AbstractWebappCommand):

    summary = 'Modify a role in the database'
    usage = 'CONFIG_FILE USER_NAME ROLE_NAME1 [ROLE_NAME2 ...]'
    min_args = 2
    max_args = None

    def execute(self, name, *roles):
        user = User.get_by(login=name)
        if not user:
            print>>sys.stderr, 'No such user!'
            return -1
        for role_name in roles:
            role = Role.get_by(name=role_name)
            if not role:
                print>>sys.stderr, 'No role named %r!' % role_name
                return -1
            user.roles.append(role)
            print 'Added role %r to user' % role_name
        db.flush()
        return 0


class ListPermissionsCommand(AbstractWebappCommand):

    summary = 'List permissions in the database'
    usage = 'CONFIG_FILE'
    min_args = max_args = 1

    def execute(self):
        for perm in Permission.select():
            print perm.name
        return 0


class ListRolesCommand(AbstractWebappCommand):

    summary = 'List roles in the database'
    usage = 'CONFIG_FILE'
    min_args = max_args = 1

    def execute(self):
        for role in Role.select():
            print '%s: %s' % (role.name,
                              ','.join([p.name for p in role.permissions]))
        return 0


class ListUsersCommand(AbstractWebappCommand):

    summary = 'List users in the database'
    usage = 'CONFIG_FILE'
    min_args = max_args = 1

    def execute(self):
        for user in User.select():
            print '%s: %s' % (user.login,
                              ','.join([r.name for r in user.roles]))
        return 0


class RemovePermissionCommand(AbstractWebappCommand):

    summary = 'Remove permission from database'
    usage = 'CONFIG_FILE PERM_NAME'
    min_args = max_args = 2

    def execute(self, name):
        perm = Permission.get_by(name=name)
        if not perm:
            print>>sys.stderr, 'No permission!'
            return -1
        if self.ask('Are you sure you want to remove that permission?'):
            perm.delete()
            db.flush()
            print 'Permission removed'


class RemoveRoleCommand(AbstractWebappCommand):

    summary = 'Remove role from database'
    usage = 'CONFIG_FILE ROLE_NAME'
    min_args = max_args = 2

    def execute(self, name):
        role = Role.get_by(name=name)
        if not role:
            print>>sys.stderr, 'No such role!'
            return -1
        if self.ask('Are you sure you want to remove that role?'):
            role.delete()
            db.flush()
            print 'Role removed'


class RemoveUserCommand(AbstractWebappCommand):

    summary = 'Remove user from database'
    usage = 'CONFIG_FILE USER_NAME'
    min_args = max_args = 2

    def execute(self, username):
        user = User.get_by(login=username)
        if not user:
            print>>sys.stderr, 'No such user!'
            return -1

        if self.ask('Are you sure you want to remove that user?'):
            user.delete()
            db.flush()
            print 'User removed'
