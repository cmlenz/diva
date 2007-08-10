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

"""Support for authentication & authorization."""

from datetime import datetime
import logging
import md5
from random import choice, random
import sha
import sys

from elixir import Entity, has_field, has_and_belongs_to_many, using_options
from paste.auth.auth_tkt import AuthTicket, BadTicket, parse_ticket
from paste.httpexceptions import HTTPUnauthorized
from paste.registry import StackedObjectProxy
from sqlalchemy import Unicode, DateTime, Integer

from webapp import config
from webapp.forms import Form
from webapp.http import abort, request, response
from webapp.routing import path_to
from webapp.templating import output, render
from webapp.ui import flash
from webapp.utils import decorator, match_ip
from webapp.validation import TextValidator, ValidationError

__all__ = ['user', 'User', 'Role', 'Permission', 'require']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('webapp.security')

class Anonymous(object):
    """A mock user object that represents an unauthenticated user."""

    def __init__(self):
        self.id = self.login = self.password = self.created = None

    @property
    def anonymous(self):
        return True

    def has_permission(self, name):
        return False

    def in_role(self, name):
        return False

    roles = frozenset()
    permissions = frozenset()


Anonymous = Anonymous()

user = StackedObjectProxy(Anonymous, name='User')
"""The current authenticated `User` when in the scope of an HTTP request."""

_algos = {'md5': md5.new, 'sha1': sha.new}

def check_password(raw, encrypted):
    """Check the given raw password string against the encrypted string.
    
    :param raw: the raw password string
    :param encrypted: the encrypted password string
    :return: ``True`` if the passwords match, ``False`` otherwise
    """
    algo, salt, hsh = encrypted.split('$')
    fn = _algos.get(algo)
    if not fn:
        raise ValueError('Unknown password algorithm %r' % algo)
    return hsh == fn(salt + raw).hexdigest()

def encrypt_password(raw, algo='sha1'):
    fn = _algos.get(algo)
    if not fn:
        raise ValueError('Unknown password algorithm %r' % algo)
    salt = fn(str(random())).hexdigest()[:5]
    hsh = fn(salt + raw).hexdigest()
    return '%s$%s$%s' % (algo, salt, hsh)

PASSWORD_CHARS = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
def generate_password(length=8, allowed_chars=PASSWORD_CHARS):
    return ''.join([choice(allowed_chars) for i in range(length)])


class User(Entity):
    """Representation of a user in the database."""

    has_field('id', Integer, primary_key=True)
    has_field('login', Unicode(255), unique=True)
    has_field('password', Unicode(128))
    has_field('created', DateTime, default=datetime.now)
    has_and_belongs_to_many('roles', of_kind='Role', inverse='users',
                            lazy=False, tablename='user_roles')
    using_options(order_by='login')

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.login)

    @property
    def anonymous(self):
        """Return whether the user is not authenticated."""
        return False

    def has_permission(self, name):
        """Return whether the user has the permission with the given name.
        
        :param name: the name of the permission
        :return: ``True`` if the user has the permission, ``False`` otherwise
        """
        return name in [perm.name for perm in self.permissions]

    def in_role(self, name):
        """Return whether the user is in the role with the given name.
        
        :param name: the name of the role
        :return: ``True`` if the user is in the role, ``False`` otherwise
        """
        return name in [role.name for role in self.roles]

    @property
    def permissions(self):
        """The set of permissions the user has."""
        permissions = set()
        for role in self.roles:
            permissions |= set(role.permissions)
        return permissions

    def check_password(self, password):
        """Check the the supplied raw password string against the encrypted
        password stored in the database.
        
        :param password: the raw password string as entered by the user
        :return: ``True`` if the given password is correct, ``False`` otherwise
        """
        return check_password(password, self.password)

    def reset_password(self, length=8, allowed_chars=PASSWORD_CHARS):
        """Reset the user's password to a randomly generated string.
        
        :param length: the length of the password to generate
        :param allowed_chars: a string containing the range of characters that
                              can be used in the generated password
        :return: the raw generated password
        """
        raw = generate_password(length=length, allowed_chars=allowed_chars)
        self.set_password(raw)
        return raw

    def set_password(self, password):
        """Set the user's password to the given raw string.
        
        The password is encrypted before being stored in the database.
        
        :param password: the raw password string
        """
        self.password = encrypt_password(password)


class Role(Entity):
    """Representation of a role in the database."""
    has_field('id', Integer, primary_key=True)
    has_field('name', Unicode(16), unique=True)
    has_field('description', Unicode(255))
    has_field('created', DateTime, default=datetime.now)
    has_and_belongs_to_many('users', of_kind='User', inverse='roles',
                            tablename='user_roles')
    has_and_belongs_to_many('permissions', of_kind='Permission',
                            inverse='roles', tablename='role_permissions')
    using_options(order_by='name')

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.name)


class Permission(Entity):
    """Representation of a permission in the database."""
    has_field('id', Integer, primary_key=True)
    has_field('name', Unicode(16), unique=True)
    has_field('description', Unicode(255))
    has_and_belongs_to_many('roles', of_kind='Role', inverse='permissions',
                            tablename='role_permissions')
    using_options(order_by='name')

    def __repr__(self):
        return '<%s %r>' % (self.__class__.__name__, self.name)


def require(authenticated=False, role=None, permission=None, host=None,
            secure=False):
    """Decorator that defines one or more authorization requirements.
    
    :param authenticated: whether the remote user is required to be logged in
    :param role: the name of a role that the remote user needs to be in
    :param permission: the name of a permission that the remote user needs to
                       have
    :param host: FIXME
    :param secure: whether a secure connection (SSL) is required
    """
    def decorate(func):

        @decorator(func)
        def wrapper(*args, **kwargs):
            __traceback_hide__ = True
            if authenticated and user.anonymous:
                abort(401)
            status = user.anonymous and 401 or 403

            if role is not None and not user.in_role(role):
                abort(status)
            if permission is not None and not user.has_permission(permission):
                abort(status)
            if host is not None and not match_ip(host):
                abort(status)
            if secure and request.scheme != 'https':
                abort(status)

            return func(*args, **kwargs)

        return wrapper
    return decorate


class LoginForm(Form.for_entity(User)):
    excluding = 'created'

    def validate_account(self, data):
        account = User.q.get_by(login=data['login'])
        if not account or not account.check_password(data['password']):
            raise ValidationError(_('The account does not exist or the '
                                    'password provided is incorrect.'))

    def validate_cookie(self, data):
        if 'auth_test' not in request.cookies:
            raise ValidationError(_('Login requires cookies to be enabled.'))
        response.delete_cookie('auth_test')


@output('login.html')
def login(request, response, next_url=None):
    """Built-in controller for form-based login."""
    form = LoginForm()
    if not next_url:
        next_url = request.headers.get('Referer', path_to('start'))

    if request.method == 'POST':
        log.debug('Handle login form submission')
        next_url = request.POST['next']
        if form.validate(request):
            userid = form['login']
            registry = request.environ['paste.registry']
            registry.register(user, User.q.get_by(login=userid))
            log.debug('User logged in as %r', userid)

            ticket = AuthTicket(config['secret_key'], userid.encode('utf-8'),
                                '0.0.0.0')
            response.set_cookie('auth_ticket', ticket.cookie_value())

            redirect_url = request.POST.get('next')
            if not redirect_url:
                redirect_url = request.headers['Referer']
            flash['info'] = _('You have successfully logged in.')
            abort(303, headers=[('Location', redirect_url)])

    log.debug('Display login form')
    response.set_cookie('auth_test', 'worked')
    return render(errors=form.errors, next_url=next_url)

def logout(request, response):
    """Built-in controller for logging out."""
    if not user.anonymous:
        log.debug('User %r logged out', user.login)
        response.delete_cookie('auth_ticket')
    redirect_url = request.headers.get('Referer', path_to('start'))
    flash['info'] = _('You have successfully logged out.')
    abort(301, headers=[('Location', redirect_url)])

def authn_filter(request, response, chain):
    userid = request.headers.get('Remote-User')

    if not userid and 'auth_ticket' in request.cookies:
        cookie_value = request.cookies['auth_ticket']
        try:
            if 'secret_key' in config:
                timestamp, userid, tokens, user_data = parse_ticket(
                    config['secret_key'], cookie_value, '0.0.0.0')
                request.headers['Remote-User'] = userid
            else:
                log.warn('No secret_key configured. Authentication is '
                         'disabled.')
        except BadTicket, e:
            log.warn('Got invalid auth ticket %r: %s', cookie_value, e)
            response.delete_cookie('auth_ticket')

    if userid:
        log.debug('User identified as %r', userid)
        registry = request.environ['paste.registry']
        registry.register(user, User.q.get_by(login=userid))

    elif '__login__' in request.POST:
        return login(request, response)

    try:
        return chain.next()(request, response, chain)
    except HTTPUnauthorized:
        log.debug('Authorization required, display login form')
        return login(request, response, next_url=request.path_info)
