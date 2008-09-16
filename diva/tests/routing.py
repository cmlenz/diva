# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
from StringIO import StringIO
import unittest

from diva import app, routing
from diva.routing import Routing, abs_url, path_to, redirect_to, redirect
from diva.testing import with_app, with_environ
from webob.exc import HTTPMovedPermanently


class RoutingTestCase(unittest.TestCase):

    @with_app()
    def test_multi_arg_match(self):
        def view_post(): pass
        routing = Routing()
        routing.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                    name='view_post')
        func, params = routing.match('/blog/2007/04/routing-test')
        self.assertEqual(func, view_post)
        self.assertEqual({'year': 2007, 'month': 4, 'slug': 'routing-test'},
                         params)

    @with_app()
    def test_multi_arg_generate(self):
        def view_post(): pass
        routing = Routing()
        routing.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                    name='view_post')
        path = routing.generate(view_post, 2007, '%02d' % 4, 'routing-test')
        self.assertEqual('/blog/2007/04/routing-test', path)

    @with_app()
    def test_parse_unnamed_route(self):
        routing = Routing()
        routing._parse(StringIO('''\
/                   -> diva.routing:redirect
    target = "/foo"
        '''))
        func, params = routing.match('/')
        self.assertEqual(func, redirect)
        self.assertEqual({'target': '/foo'}, params)

    @with_app()
    def test_parse_unnamed_route_indented(self):
        routing = Routing()
        routing._parse(StringIO('''\
            /       -> diva.routing:redirect
    target = "/foo"
        '''))
        func, params = routing.match('/')
        self.assertEqual(func, redirect)
        self.assertEqual({'target': '/foo'}, params)


class AbsUrlTestCase(unittest.TestCase):

    @with_environ(host='example.com')
    def test_abs_url(self):
        self.assertEqual('http://example.com/blog/', abs_url('/blog/'))

    @with_environ(host='example.com', path_info='/blog/')
    def test_abs_url_from_relative(self):
        self.assertEqual('http://example.com/test/', abs_url('../test/'))

    @with_environ(host='example.com', path_info='/blog/')
    def test_abs_url_scheme_override(self):
        self.assertEqual('https://example.com/test/',
                         abs_url('../test/', scheme='https'))

    @with_environ(host='example.com', path_info='/blog/')
    def test_abs_url_host_override(self):
        self.assertEqual('http://example.org/blog/',
                         abs_url('/blog/', host='example.org'))

    @with_environ(host='example.com', path_info='/blog/')
    def test_abs_url_scheme_and_host_override(self):
        self.assertEqual('https://example.org/blog/',
                         abs_url('/blog/', scheme='https', host='example.org'))


class RedirectToTestCase(unittest.TestCase):

    @with_environ(host='example.com')
    def test_absolute(self):
        try:
            redirect_to('http://example.org/')
            self.fail('Excepted HTTPMovedPermanently exception')
        except HTTPMovedPermanently, e:
            self.assertEqual('http://example.org/', e.headers['Location'])

    @with_environ(host='example.com')
    def test_server_relative(self):
        try:
            redirect_to('/foo')
            self.fail('Excepted HTTPMovedPermanently exception')
        except HTTPMovedPermanently, e:
            self.assertEqual('http://example.com/foo', e.headers['Location'])

    @with_environ(host='example.com')
    def test_named_route(self):
        app.routing.add('/foo', 'foo')
        try:
            redirect_to('foo')
            self.fail('Excepted HTTPMovedPermanently exception')
        except HTTPMovedPermanently, e:
            self.assertEqual('http://example.com/foo', e.headers['Location'])

    @with_environ(host='example.com')
    def test_named_route_with_posargs(self):
        app.routing.add('/foo', 'foo')
        try:
            redirect_to('foo', 'bar')
            self.fail('Excepted HTTPMovedPermanently exception')
        except HTTPMovedPermanently, e:
            self.assertEqual('http://example.com/foo', e.headers['Location'])

    @with_environ(host='example.com')
    def test_route_function(self):
        def foo(request, response): pass
        app.routing.add('/foo', foo)
        try:
            redirect_to(foo)
            self.fail('Excepted HTTPMovedPermanently exception')
        except HTTPMovedPermanently, e:
            self.assertEqual('http://example.com/foo', e.headers['Location'])


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(RoutingTestCase, 'test'))
    suite.addTest(unittest.makeSuite(AbsUrlTestCase, 'test'))
    suite.addTest(unittest.makeSuite(RedirectToTestCase, 'test'))
    suite.addTest(doctest.DocTestSuite(routing))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
