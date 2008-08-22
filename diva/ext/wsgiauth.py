# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""WSGI middleware for HTTP authentication."""

from base64 import b64decode
import logging
import random
from urllib2 import parse_http_list

from diva.server import watch_file
from diva.util import any, hex_digest

__all__ = ['BasicAuthMiddleware', 'DigestAuthMiddleware']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.ext.authmiddleware')


class BasicAuthMiddleware(object):
    """A simple HTTP basic authentication implementation (RFC 2617) usable
    as WSGI middleware.
    """

    def __init__(self, application, filename, realm, paths=None):
        self.application = application
        self.filename = filename
        self.realm = realm
        if not paths:
            paths = ['']
        self.paths = paths
        self.passwords = {}
        self._load(filename)

    def _load(self, filename):
        """Load account information from a password file that lists every
        account on a separate line, each having the username and password
        separated by a colon.
        """
        log.debug('Loading basic auth accounts from %s', filename)
        fileobj = open(filename, 'r')
        try:
            watch_file(filename)
            for line in fileobj.readlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    username, password = line.split(':')
                except ValueError:
                    log.warn('Invalid password line in %s: %s', filename, line)
                    continue
                self.passwords[username] = password
            if not self.passwords:
                log.warn('Found no users in file %s', self.filename)
        finally:
            fileobj.close()

    def _send_challenge(self, environ, start_response, stale='false'):
        """Send a basic challange to the browser."""
        start_response('401 Unauthorized', [
            ('WWW-Authenticate', 'Basic realm="%s"' % self.realm)
        ])
        return ['']

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO')
        protected = False
        for protected_path in self.paths:
            if path.startswith(protected_path):
                protected = True
                break
        if not protected:
            return self.application(environ, start_response)

        header = environ.get('HTTP_AUTHORIZATION')
        if not header or not header.startswith('Basic'):
            return self._send_challenge(environ, start_response)

        creds = b64decode(header[6:]).split(':')
        if len(creds) != 2:
            return self._send_challenge(environ, start_response)

        username, password = creds
        if password != self.passwords.get(username):
            log.warn('Invalid username or password')
            return self._send_challenge(environ, start_response)

        environ['AUTH_TYPE'] = 'Basic'
        environ['REMOTE_USER'] = username
        return self.application(environ, start_response)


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
            paths = ['']
        self.paths = paths
        self.hash = {}
        self.active_nonces = []
        self._load(filename)

    def _load(self, filename):
        """Load account information from apache style htdigest files, only
        users from the specified realm are used
        """
        log.debug('Loading basic auth accounts from %r', filename)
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

    def _parse_header(self, authorization):
        params = {}
        for param in parse_http_list(authorization):
            name, value = param.split('=', 1)
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            params[name] = value
        return params

    def _send_challenge(self, environ, start_response, stale='false'):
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
        protected = False
        for protected_path in self.paths:
            if path.startswith(protected_path):
                protected = True
                break
        if not protected:
            return self.application(environ, start_response)

        header = environ.get('HTTP_AUTHORIZATION')
        if not header or not header.startswith('Digest'):
            return self._send_challenge(environ, start_response)

        # Invalid response?
        auth = self._parse_header(header[7:])
        if any(key for key in ('username', 'realm', 'nonce', 'uri', 'response',
                               'nc', 'cnonce') if key not in auth):
            self._send_challenge(environ, start_response)

        # Unknown user?
        if auth['username'] not in self.hash:
            log.warn('Unknown user %r', auth['username'])
            return self._send_challenge(environ, start_response)

        kd = lambda *args: hex_digest(':'.join(args), algo='md5')
        a1 = self.hash[auth['username']]
        a2 = kd(environ['REQUEST_METHOD'], auth['uri'])

        # Is the response correct?
        expected = kd(a1, auth['nonce'], auth['nc'], auth['cnonce'],
                      auth['qop'], a2)
        if auth['response'] != expected:
            log.warn('Incorrect digest for %r', auth['username'])
            return self._send_challenge(environ, start_response)

        # Is the nonce active, if not ask the client to use a new one
        if auth['nonce'] not in self.active_nonces:
            return self._send_challenge(environ, start_response, stale='true')
        self.active_nonces.remove(auth['nonce'])

        environ['AUTH_TYPE'] = 'Digest'
        environ['REMOTE_USER'] = auth['username']
        return self.application(environ, start_response)
