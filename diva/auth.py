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

In addition, a hybrid mode is supported, where the actual authentication is
performed externally, but a cookie is used to propagate the authentication
information to parts of the application that are not protected by external
authentication.
"""

from base64 import b64decode
from datetime import datetime, timedelta
import logging
import random
import struct
from time import time
from urllib2 import parse_http_list

from diva import app
from diva.core import ApplicationMixIn, register_filter
from diva.forms import Form, TextValidator, ValidationError
from diva.http import abort
from diva.i18n import gettext
from diva.routing import redirect_to
from diva.server import watch_file
from diva.templating import output, render
from diva.util import any, hex_digest, import_string, parse_bool

__all__ = ['assert_authorized', 'AuthenticationRequired', 'NotAuthorized']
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


def assert_authorized(action=None, resource=None):
    """Ensure that the current principal is allowed to perform the given
    action on the specified resource.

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


class AuthTicket(object):
    """Support for generating and parsing cookie values compatible with the
    ``mod_auth_tkt`` mechanism.
    """

    def __init__(self, user_id, ip, tokens=(), user_data='', secret=None,
                 timestamp=None):
        self.user_id = user_id
        self.ip = ip
        self.tokens = tokens
        self.user_data = user_data
        if not secret:
            secret = app.config.get('auth_secret')
        self.secret = secret
        if not timestamp:
            timestamp = time()
        self.timestamp = int(timestamp)

    def __str__(self):
        tokens = ','.join(self.tokens)
        digest = self.digest()
        value = '%s%08x%s!' % (digest, self.timestamp, self.user_id)
        if self.tokens:
            value += ','.join(self.tokens) + '!'
        value += self.user_data
        return value

    def digest(self):
        iptstamp = ''.join(map(chr, map(int, self.ip.split('.')))) + \
                   struct.pack('!I', self.timestamp)
        def _encode(string):
            if isinstance(string, unicode):
                string = string.encode('utf8')
            return string
        digest = hex_digest(
            iptstamp + _encode(self.secret) + _encode(self.user_id) +
            '\0' + _encode(','.join(self.tokens)) +
            '\0' + _encode(self.user_data),
            algo='md5'
        )
        return hex_digest(digest + self.secret, algo='md5')

    @classmethod
    def parse(cls, ticket, ip, secret=None):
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

        obj = cls(user_id, ip, tokens.split(','), user_data, secret=secret,
                  timestamp=timestamp)
        if obj.digest() != digest:
            raise ValueError('Incorrect digest')

        return obj


def set_auth_ticket(username, tokens=(), user_data=''):
    """Set a response cookie containing a generated authentication cookie for
    the given username.
    """
    config = app.config
    request = app.ctxt.request
    auth_secret = config.get('auth_secret')

    if auth_secret and 'auth_ticket' not in request.headers:
        # Ignore the IP address?
        if parse_bool(config.get('auth_ticket_ignoreip')):
            ip = '0.0.0.0'
        else:
            ip = request.remote_addr

        auth_ticket = AuthTicket(username, ip, tokens, user_data,
                                 secret=auth_secret)
        app.ctxt.response.set_cookie('auth_ticket', str(auth_ticket))


class LoginForm(Form):
    """Basic login form."""
    username = TextValidator(required=True, min_length=4)
    password = TextValidator(required=True, min_length=6)

    def validate_password(self, data):
        if not app.authenticate(data['username'], password=data['password']):
            raise ValidationError(gettext('Invalid username or password'))


@output('login.html')
def login(request, response, form_class=LoginForm):
    """Request handler that provides a form to allow users to log in, or just
    sets an cookie if authentication information is already present.
    
    :param request: the HTTP request
    :param response: the HTTP response
    :param form_class: the `Form` subclass to use for validating user input
    """
    auth_secret = app.config.get('auth_secret')
    if app.ctxt.principal:
        set_auth_ticket(app.ctxt.principal.name)
        redirect_to(request.GET.get('back', request.referer))
    elif not auth_secret:
        log.warn('No auth_secret configured, cookie-based authentication '
                 'disabled.')
        abort(501)

    if isinstance(form_class, basestring):
        form_class = import_string(form_class)
    form = form_class()
    if request.method == 'POST':
        back = request.POST.get('back', request.application_url)
        if form.validate(request.POST):
            set_auth_ticket(form['username'])
            redirect_to(back)
    else:
        back = request.GET.get('back', request.referer)

    return render(errors=form.errors, back=back)


def logout(request, response):
    """Request handler that logs the user out of an authenticated session.
    
    Note that for HTTP authentication, this does not actual clear the
    authentication session, but rather only removes the cookie. Unfortunately
    there is no robust way to clear an HTTP authentication session that works
    across browsers.
    
    :param request: the HTTP request
    :param response: the HTTP response
    """
    if 'auth_ticket' in request.cookies:
        response.delete_cookie('auth_ticket')

    back = request.GET.get('back', request.referer)
    redirect_to(back or request.application_url)


@register_filter('authentication', requires='templating')
def authn_filter(request, response, chain):
    """Request filter providing authentication support."""
    config = app.config
    remote_user = request.environ.get('REMOTE_USER')

    if not remote_user and 'auth_ticket' in request.cookies:
        auth_secret = config.get('auth_secret')
        if auth_secret:
            # Ignore the IP address?
            if parse_bool(app.config.get('auth_ticket_ignoreip')):
                ip = '0.0.0.0'
            else:
                ip = request.remote_addr

            # Parse the authentication ticket
            try:
                ticket = AuthTicket.parse(request.cookies['auth_ticket'],
                                          ip, secret=auth_secret)
            except ValueError, e:
                log.warn('Invalid authentication ticket: %s', e)
            else:
                # Check whether the ticket has expired
                timeout = config.get('auth_ticket_timeout')
                if timeout:
                    expires = datetime.utcfromtimestamp(ticket.timestamp) + \
                              timedelta(minutes=int(timeout))
                    if expires < datetime.utcnow():
                        log.debug('Authentication ticket for %r expired',
                                  ticket.user_id)
                        user_id = None
                        response.delete_cookie('auth_ticket')

                request.environ['REMOTE_USER'] = remote_user = ticket.user_id
        else:
            log.warn('No auth_secret configured, cookie-based '
                     'authentication disabled.')

    principal = None
    if remote_user:
        principal = app.authenticate(remote_user)
        if principal:
            log.debug('Remote user identified as %r', principal)
    if principal is None:
        principal = Anonymous
    app.ctxt.principal = principal

    try:
        try:
            return chain.next()(request, response, chain)
        finally:
            if hasattr(app.ctxt, 'context'):
                app.ctxt.context['user'] = principal
    except AuthenticationRequired, e:
        redirect_to('login', back=request.url)
    except NotAuthorized, e:
        abort(403)


# Password management functions

def check_password(password, encrypted):
    """Check a raw password against its encrypted form.

    :param password: the raw password
    :param encrypted: the encripted password
    :return: whether the passwords match
    :see: encrypt_password
    """
    algo, salt, digest = encrypted.split('$')
    return digest == hex_digest(salt + password, algo=algo)


def encrypt_password(password, algo='sha1'):
    """Encrypt the given raw password."""
    salt = hex_digest(random.random(), algo=algo)[:5]
    digest = hex_digest(salt + password, algo=algo)
    return '%s$%s$%s' % (algo, salt, digest)


def generate_password(digits=True, lower=True, upper=False, length=8):
    """Generate a random password containing ASCII characters.

    By default this function generates passwords including digits and
    lower-case characters, arranged in an order that takes into account the
    position of the corresponding keys in common western keyboard layouts.

    :param digits: whether to include digits
    :param lower: whether to include lower-case alphabetic characters
    :param upper: whether to include upper-case alphabetic characters
    :param length: the length of the password to generate
    :return: the generated password
    :rtype: `str`
    """
    left = (digits and '23456' or '') + (lower and 'qwertasdfgyxcvb' or '') + \
           (upper and 'QWERTASDFGYXCVB' or '')
    right = (digits and '789' or '') + (lower and 'uiophjknm' or '') + \
            (upper and 'ZUPHJKLNM' or '')
    return ''.join([random.choice((left, right)[i % 2]) for i in range(length)])


# WSGI middleware for HTTP authentication

class DigestAuthMiddleware(object):
    """A simple HTTP digest authentication implementation (RFC 2617) usable
    as WSGI middleware.
    """

    MAX_NONCES = 100

    def __init__(self, application, filename, realm, paths=None):
        self.application = application
        self.filename = filename
        self.realm = realm
        if not paths:
            paths = ['/']
        self.paths = paths
        self.hash = {}
        self.active_nonces = []
        self.load(filename)

    def load(self, filename):
        """Load account information from apache style htdigest files, only
        users from the specified realm are used
        """
        fileobj = open(filename, 'r')
        try:
            watch_file(filename)
            for line in fileobj.readlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    username, realm, a1 = line.split(':')
                except ValueError:
                    log.warn('Invalid digest line in %s: %s', filename, line)
                    continue
                if realm == self.realm:
                    self.hash[username] = a1
            if not self.hash:
                log.warn('Found no users in realm %s', self.realm)
        finally:
            fileobj.close()

    def parse_header(self, authorization):
        params = {}
        for param in parse_http_list(authorization):
            name, value = param.split('=', 1)
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            params[name] = value
        return params

    def send_challenge(self, environ, start_response, stale='false'):
        """Send a digest challange to the browser. Record used nonces
        to avoid replay attacks.
        """
        nonce = hex_digest(random.random())[:32]
        self.active_nonces.append(nonce)
        if len(self.active_nonces) > self.MAX_NONCES:
            self.active_nonces = self.active_nonces[-self.MAX_NONCES:]

        start_response('401 Unauthorized', [
            ('WWW-Authenticate',
             'Digest realm="%s", nonce="%s", qop="auth", stale="%s"' % (
                self.realm, nonce, stale
            ))
        ])
        return ['']

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO')
        if path not in self.paths:
            return self.application(environ, start_response)

        header = environ.get('HTTP_AUTHORIZATION')
        if not header or not header.startswith('Digest'):
            return self.send_challenge(environ, start_response)

        # Invalid response?
        auth = self.parse_header(header[7:])
        if any(key for key in ('username', 'realm', 'nonce', 'uri', 'response',
                               'nc', 'cnonce') if key not in auth):
            self.send_challenge(environ, start_response)

        # Unknown user?
        if auth['username'] not in self.hash:
            log.warn('Unknown user %r', auth['username'])
            return self.send_challenge(environ, start_response)

        kd = lambda *args: hex_digest(':'.join(args), algo='md5')
        a1 = self.hash[auth['username']]
        a2 = kd(environ['REQUEST_METHOD'], auth['uri'])

        # Is the response correct?
        expected = kd(a1, auth['nonce'], auth['nc'], auth['cnonce'],
                      auth['qop'], a2)
        if auth['response'] != expected:
            return self.send_challenge(environ, start_response)

        # Is the nonce active, if not ask the client to use a new one
        if auth['nonce'] not in self.active_nonces:
            return self.send_challenge(environ, start_response, stale='true')
        self.active_nonces.remove(auth['nonce'])

        environ['AUTH_TYPE'] = 'Digest'
        environ['REMOTE_USER'] = auth['username']
        return self.application(environ, start_response)
