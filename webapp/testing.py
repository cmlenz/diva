# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Utilities for autmated testing."""

from StringIO import StringIO
import sys
import unittest

from webapp.core import Application
from webapp.utils import decorator

def make_environ(server_protocol='HTTP/1.0', server_name='127.0.0.1',
                 server_port=None, method='GET', script_name='',
                 path_info='/', query_string='', remote_user=None,
                 url_scheme='http', host=None, body='', content_type=None):
    environ = {
        'wsgi.version': (1, 0),
        'wsgi.run_once': 0,
        'wsgi.multithread': 0,
        'wsgi.multiprocess': 0,
        'wsgi.url_scheme': url_scheme,
        'wsgi.input': StringIO(body),
        'wsgi.errors': StringIO(),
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
    if host is not None:
        environ['HTTP_HOST'] = host
    return environ

def with_app(cls, **config):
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
            testbed = Testbed(app, **environ_kwargs)
            testbed.startup()
            return func(*args, **kwargs)
            testbed.shutdown()
        return wrapper
    return decorate


class Testbed(object):

    def __init__(self, app, **kwargs):
        self.app = app
        self.environ = make_environ(**kwargs)

    def startup(self):
        self.app.prepare(self.environ)

    def shutdown(self):
        self.app.cleanup(self.environ)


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
