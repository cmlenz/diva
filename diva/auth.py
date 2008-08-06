# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Simple but flexible framework for authentication and authorization.

To use this, an Application sub-class would inherit from `AuthMixIn` in
addition to `Application`, and override any of the methods it needs to
implement custom behavior.

The application code can then use the `require` function provided by this
module to check whether the remote user can perform some action on a given
resource. Actions and resources are opaque to the framework and can be
implemented by a given application as needed, for example by using strings for
actions and URIs for objects, or by not using resource-level authorization at
all, etc.

This module supports two forms of authenticating users:
 * External authentication: implemented by the web server or WSGI middleware,
   both resulting in the `REMOTE_USER` environ variable being set without the
   application dealing with the authentication method itself.
 * Form-based authentication: implemented by this module, a customizable
   login form template, and the `Application` subclass (which performs the
   actual authentication).

TODO: Maybe this module should provide WSGI middleware for Basic and Digest
authentication?



"""

from datetime import datetime, timedelta
import logging
try:
    from hashlib import md5
except ImportError:
    from md5 import new as md5
from time import time

from diva import app, filters
from diva.core import ApplicationMixIn
from diva.forms import Form, TextValidator, ValidationError
from diva.http import abort
from diva.i18n import gettext
from diva.routing import redirect_to
from diva.templating import output, render
from diva.util import parse_bool

__all__ = ['make_ticket', 'require']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.auth')


class AuthenticationRequired(Exception):
    """Exception raised when authorization fails for an anonymous user."""


class NotAuthorized(Exception):
    """Exception raised when authorization fails for an authenticated user."""


class Principal(object):
    """Base for classes that represent a remote user. This can be subclasses
    and extended to accustom application-specific requirements.
    """

    def __init__(self, name):
        self.name = name

    def __nonzero__(self):
        return self.name is not None

    def __repr__(self):
        return '<%s %r>' % (type(self).__name__, self.name)

    def __unicode__(self):
        return self.name

    def can(self, action=None, resource=None):
        """Check whether this principal is allowed to perform the given action
        on some resource.
        
        :rtype: `bool`
        """
        return app.is_authorized(self, action=action, resource=resource)

    @property
    def is_anonymous(self):
        return self.name is None


class Anonymous(Principal):
    """Singleton object representing not authenticated users."""

    def __init__(self):
        Principal.__init__(self, None)

    def __repr__(self):
        return '<%s>' % (type(self).__name__)

    def __unicode__(self):
        return 'anonymous'


Anonymous = Anonymous()


class AuthMixIn(ApplicationMixIn):
    """Mixin class for application subclasses to add basic authentication and
    authorization capabilities.
    """

    def authenticate(self, name, password=None):
        """Authenticate the given user and return a principal object, or `None`
        if the credentials are incorrect.

        For form-based login, this function is called with a `password` keyword
        argument. For external authentication, only the username is provided,
        as the actual authentication has already been performed successfully.

        In general, this method should perform a mapping of the login name to
        a domain object representing the user for the purposes of the
        application. This object is expected to be an instance of the
        `Principal` class, or some other class with a compatible interface.

        :param name: the login name
        :type name: `basestring`
        :param password: the password in clear text if form-based
                         authentication is used, otherwise `None`
        :type password: `basestring`
        """
        return None

    def is_authorized(self, principal, action=None, resource=None):
        """Should be implemented for authorization checks.

        The default implementation allows anyone to do anything (it simply
        returns `True`).

        :param principal: 
        :param action: 
        :param resource: 
        """
        return True

    def contribute_filters(self):
        """Contribute the authentication filter to the default set of request
        filters.
        """
        return [authn_filter]


def require(action=None, resource=None):
    """Ensure that the current principal is allowed to perform the given
    action of the specified resource.
    
    :raise AuthenticationRequired: if the user is not authenticated, and
                                   anonymous users are not allowed to perform
                                   the action
    :raise NotAuthorized: if the user is authenticated but not allowed to
                          perform the action
    """
    principal = getattr(app.ctxt, 'principal', None)
    log.debug('Is %r authorized for %r on %r?', principal, action, resource)
    if not app.is_authorized(principal, action=action, resource=resource):
        log.debug('%r not authorized for %r on %r', principal, action, resource)
        if not principal:
            raise AuthenticationRequired()
        raise NotAuthorized()


class LoginForm(Form):
    """Basic login form."""
    username = TextValidator(required=True)
    password = TextValidator(required=True)

    def validate_password(self, data):
        if not app.authenticate(data['username'], password=data['password']):
            raise ValidationError(gettext('Invalid username or password'))


@output('login.html')
def login(request, response, form=LoginForm):
    """Request handler that provides a form to allow users to log in."""

    auth_secret = app.config.get('auth_secret')
    if not auth_secret:
        log.warn('No auth_secret configured, cookie-based authentication '
                 'disabled.')
        abort(501)

    form = LoginForm()
    if request.method == 'POST':
        back_url = request.POST.get('back', request.application_url)
        if form.validate(request.POST):
            if parse_bool(app.config.get('auth_ticket_ignoreip')):
                ip = '0.0.0.0'
            else:
                ip = request.remote_addr
            auth_ticket = make_ticket(auth_secret, form['username'], ip)
            response.set_cookie('auth_ticket', auth_ticket)
            redirect_to(back_url)
    else:
        back_url = request.GET.get('back', request.referer)

    return render(errors=form.errors, back_url=back_url)


def logout(request, response):
    """Request handler that logs the user out of an authenticated session."""
    if 'auth_ticket' in request.cookies:
        response.delete_cookie('auth_ticket')

    back_url = request.GET.get('back', request.referer)
    redirect_to(back_url or request.application_url)


@filters.register('authentication', requires='templating')
def authn_filter(request, response, chain):
    """Request filter providing authentication support."""
    config = app.config
    remote_user = request.environ.get('REMOTE_USER')

    if not remote_user and 'auth_ticket' in request.cookies:
        auth_ticket = request.cookies['auth_ticket']
        auth_secret = config.get('auth_secret')
        if auth_secret:
            # Ignore the IP address?
            if parse_bool(app.config.get('auth_ticket_ignoreip')):
                ip = '0.0.0.0'
            else:
                ip = request.remote_addr

            # Parse the authentication ticket
            try:
                timestamp, user_id, _, _ = parse_ticket(
                    auth_secret, auth_ticket, request.remote_addr
                )
            except ValueError, e:
                log.warn('Invalid authentication ticket: %s', e)
            else:
                # Check whether the ticket has expired
                timeout = config.get('auth_ticket_timeout')
                if timeout:
                    expires = datetime.utcfromtimestamp(timestamp) + \
                              timedelta(minutes=int(timeout))
                    if expires < datetime.utcnow():
                        log.debug('Authentication ticket for %r expired',
                                  user_id)
                        user_id = None
                        response.delete_cookie('auth_ticket')

                request.environ['REMOTE_USER'] = remote_user = user_id
        else:
            log.warn('No auth_secret configured, cookie-based '
                     'authentication disabled.')

    principal = Anonymous
    if remote_user:
        principal = app.authenticate(remote_user)
        if principal:
            log.info('Remote user identified as %r', principal)
    app.ctxt.principal = principal

    try:
        try:
            return chain.next()(request, response, chain)
        finally:
            if hasattr(app.ctxt, 'context'):
                app.ctxt.context['principal'] = principal
    except AuthenticationRequired, e:
        redirect_to('login', back=request.url)
    except NotAuthorized, e:
        abort(403)


def make_ticket(secret, user_id, ip, tokens=(), user_data=''):
    """Generate an authentication ticket that can be used as a cookie value.
    
    >>> make_ticket('my secret', 'john', '127.0.0.1')
    '8ec34cf9ab665bcf9f16d86f311e09b700000000john!'
    >>> make_ticket('my secret', 'john', '127.0.0.1', tokens=('foo', 'bar'))
    'a0e9c4912d1a14715668336f60bbc21500000000john!foo,bar!'
    >>> make_ticket('my secret', 'john', '127.0.0.1', user_data='my data')
    '6ecde70f50540b30188a70e01c0178e100000000john!my data'
    >>> make_ticket('my secret', 'john', '127.0.0.1', tokens=('foo', 'bar'),
    ...             user_data='foo bar')
    'ecce539aae1264d83ff4582a10d5882000000000john!foo,bar!foo bar'
    """
    timestamp = int(time())
    tokens = ','.join(tokens)
    digest = _calculate_digest(ip, timestamp, secret, user_id, tokens,
                              user_data)
    value = '%s%08x%s!' % (digest, timestamp, user_id)
    if tokens:
        value += tokens + '!'
    value += user_data
    return value


def parse_ticket(secret, ticket, ip):
    """Parse the authentication ticket, returning (timestamp, user_id, tokens, user_data).
    
    >>> parse_ticket('my secret',
    ...              '8ec34cf9ab665bcf9f16d86f311e09b700000000john!',
    ...              '127.0.0.1')
    (0, 'john', [''], '')
    
    >>> parse_ticket('my secret',
    ...              'ecce539aae1264d83ff4582a10d5882000000000john!foo,bar!foo bar',
    ...              '127.0.0.1')
    (0, 'john', ['foo', 'bar'], 'foo bar')
    """
    ticket = ticket.strip('"')
    digest = ticket[:32]
    try:
        timestamp = int(ticket[32:40], 16)
    except ValueError, e:
        raise ValueError('Timestamp is not a hex integer: %s' % e)
    try:
        user_id, data = ticket[40:].split('!', 1)
    except ValueError:
        raise ValueError('user_id is not followed by !')
    if '!' in data:
        tokens, user_data = data.split('!', 1)
    else:
        tokens, user_data = '', data

    expected = _calculate_digest(ip, timestamp, secret, user_id, tokens,
                                user_data)
    if expected != digest:
        raise ValueError('Incorrect digest')

    tokens = tokens.split(',')
    return (timestamp, user_id, tokens, user_data)


def _calculate_digest(ip, timestamp, secret, user_id, tokens='', user_data=''):
    t = int(timestamp)
    ts = [
        (t & 0xff000000) >> 24,
        (t & 0xff0000) >> 16,
        (t & 0xff00) >> 8,
        (t & 0xff)
    ]
    iptstamp = ''.join(map(chr, map(int, ip.split('.'))) + map(chr, ts))
    def _encode(string, encoding='utf8'):
        if isinstance(string, unicode):
            string = string.encode(encoding)
        return string
    digest = md5(
        iptstamp + _encode(secret) + _encode(user_id) +
        '\0' + _encode(tokens) + '\0' + _encode(user_data)
    ).hexdigest()
    return md5(digest + secret).hexdigest()
