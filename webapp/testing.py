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

"""Utilities for autmated testing."""

from StringIO import StringIO
import sys
import unittest

import elixir

from webapp.core import Application
from webapp.database import Version
from webapp.security import User, Role, Permission
from webapp.session import Session
from webapp.templating import context, template
from webapp.utils import decorator

def make_environ(server_protocol='HTTP/1.0', server_name='127.0.0.1',
                 server_port=None, method='GET', script_name='',
                 path_info='/', query_string='', remote_user=None,
                 url_scheme='http'):
    environ = {
        'wsgi.version': (1, 0),
        'wsgi.run_once': 0,
        'wsgi.multithread': 0,
        'wsgi.multiprocess': 0,
        'wsgi.url_scheme': url_scheme,
        'wsgi.input': StringIO(''),
        'wsgi.errors': StringIO(),
        'SERVER_NAME': server_name,
        'SERVER_PROTOCOL': server_protocol,
        'SERVER_PORT': server_port or {'http': 80, 'https': 443}[url_scheme],
        'REQUEST_METHOD': method,
        'SCRIPT_NAME': script_name,
        'PATH_INFO': path_info,
        'QUERY_STRING': query_string,
    }
    if remote_user is not None:
        environ['REMOTE_USER'] = remote_user
    return environ

def update_environ(environ, server_protocol=None, server_name=None,
                   server_port=None, method=None, script_name=None,
                   path_info=None, query_string=None, remote_user=None,
                   url_scheme=None):
    environ = environ.copy()
    if method is not None:
        environ['REQUEST_METHOD'] = method.upper()
    if path_info is not None:
        environ['PATH_INFO'] = path_info
    return environ

def with_environ(**kwargs):
    testbed = Testbed(make_environ(**kwargs))
    def decorate(func):
        @decorator(func)
        def wrapper(*args, **kwargs):
            testbed.startup()
            return func(testbed, *args, **kwargs)
            testbed.shutdown()
        return wrapper
    return decorate


class Testbed(object):

    class Results(object):

        def __init__(self):
            self.status = None
            self.headers = None
            self.body = []

        def __call__(self, status, headers):
            self.status = status
            self.headers = headers
            self.context = context._current_obj()
            self.template = template._current_obj()
            return self.body.append

    def __init__(self, environ, global_config=None, **local_config):
        if 'package' not in local_config:
            module = sys._getframe(2).f_globals['__name__']
            local_config['package'] = module.split('.', 1)[0]
        local_config.setdefault('database', 'sqlite:///:memory:')
        self.app = Application(global_config or {}, **local_config)
        self.environ = environ

    def startup(self):
        self.app._prepare(self.environ)
        elixir.create_all()

    def shutdown(self):
        elixir.drop_all()
        self.app._cleanup(self.environ)

    def handle(self, environ):
        results = self.Results()
        environ['webapp.testing'] = True
        try:
            for output in self.app(environ, results):
                results.body.append(output)
        finally:
            results.body = ''.join(results.body)
            del environ['webapp.testing']
        return results

    def get(self, path, **params):
        return self.handle(
            update_environ(self.environ, method='GET', path_info=path)
        )

    def post(self, path, **params):
        return self.handle(
            update_environ(self.environ, method='POST', path_info=path)
        )


def Mock(bases=(), *args, **kwargs):
    """Factory for dummy classes that can be used as replacement for the real
    implementation in tests.

    Base classes for the mock can be specified using the first parameter, which
    must be either a tuple of class objects or a single class object. If the
    bases parameter is omitted, the base class of the mock will be ``object``.

    So to create a mock that is derived from the builtin dict type, you can do:

    >>> mock = Mock(dict)
    >>> mock['foo'] = 'bar'
    >>> mock['foo']
    'bar'

    Attributes of the class can be added using additional keyword parameters:

    >>> mock = Mock(foo='bar')
    >>> mock.foo
    'bar'

    Objects produced by this function have the special feature of not requiring
    the  ``self`` parameter on methods, because you should keep data at the
    scope of the test function. So you can just do:

    >>> mock = Mock(add=lambda x,y: x+y)
    >>> mock.add(1, 1)
    2

    To access attributes from the mock object from inside a lambda function,
    just access the mock itself:

    >>> mock = Mock(dict, do=lambda x: 'going to the %s' % mock[x])
    >>> mock['foo'] = 'bar'
    >>> mock.do('foo')
    'going to the bar'

    Because assignments or other types of statements don't work in lambda
    functions, assigning to a local variable from a mock function requires some
    extra work:

    >>> myvar = [None]
    >>> mock = Mock(set=lambda x: myvar.__setitem__(0, x))
    >>> mock.set(1)
    >>> myvar[0]
    1
    """
    if not isinstance(bases, tuple):
        bases = (bases,)
    cls = type('Mock', bases, {})
    self = cls(*args)
    for name, value in kwargs.items():
        setattr(self, name, value)
    return self
