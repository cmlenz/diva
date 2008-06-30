# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Utilities for autmated testing."""

from StringIO import StringIO

from diva.core import Application
from diva.utils import decorator


def make_environ(server_protocol='HTTP/1.0', server_name='127.0.0.1',
                 server_port=None, method='GET', script_name='',
                 path_info='/', query_string='', remote_user=None,
                 url_scheme='http', host=None, body='', content_type=None,
                 headers=None):
    environ = {
        'wsgi.version': (1, 0),
        'wsgi.run_once': 0,
        'wsgi.multithread': 0,
        'wsgi.multiprocess': 0,
        'wsgi.url_scheme': url_scheme,
        'wsgi.input': StringIO(body),
        'wsgi.errors': StringIO(),
        'diva.testing': True,
        'SERVER_NAME': server_name,
        'SERVER_PROTOCOL': server_protocol,
        'SERVER_PORT': server_port or {'http': 80, 'https': 443}[url_scheme],
        'REQUEST_METHOD': method,
        'SCRIPT_NAME': script_name,
        'PATH_INFO': path_info,
        'QUERY_STRING': query_string,
        'CONTENT_LENGTH': len(body)
    }
    if remote_user is not None:
        environ['REMOTE_USER'] = remote_user
    if content_type is not None:
        environ['CONTENT_TYPE'] = content_type
    if headers is None:
        headers = {}
    if host is not None:
        headers['Host'] = host
    for name, value in headers.items():
        environ['HTTP_%s' % name.upper().replace('-', '_')] = value
    return environ


def with_app(cls=Application, **config):
    app = cls(**config)
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            return func(app, *args, **kwargs)
        return wrapper
    return decorate


def with_environ(**kwargs):
    environ_kwargs = kwargs
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            args = list(args)
            for arg in args:
                if isinstance(arg, Application):
                    app = arg
                    args.remove(arg)
                    break
            else:
                app = Application()
            environ = make_environ(**environ_kwargs)
            app.prepare(environ)
            return func(*args, **kwargs)
            app.cleanup(environ)
        return wrapper
    return decorate
