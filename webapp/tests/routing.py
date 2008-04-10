# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webapp import routing
from webapp.routing import Routing, abs_url, path_to, redirect_to
from webapp.testing import with_environ


class RoutingTestCase(unittest.TestCase):

    def test_multi_arg_match(self):
        def view_post(): pass
        map = Routing()
        map.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                name='view_post')
        func, params = map.match('/blog/2007/04/routing-test')
        self.assertEqual(func, view_post)
        self.assertEqual({'year': 2007, 'month': 4, 'slug': 'routing-test'},
                         params)

    def test_multi_arg_generate(self):
        def view_post(): pass
        map = Routing()
        map.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                name='view_post')
        path = map.generate(view_post, 2007, 4, 'routing-test')


class AbsUrlTestCase(unittest.TestCase):

    @with_environ(host='example.com')
    def test_abs_url(self):
        self.assertEqual('http://example.com/blog/', abs_url('/blog/'))

    @with_environ(host='example.com', path_info='/blog/')
    def test_abs_url_from_relative(self):
        self.assertEqual('http://example.com/test/', abs_url('../test/'))


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(RoutingTestCase, 'test'))
    suite.addTest(unittest.makeSuite(AbsUrlTestCase, 'test'))
    suite.addTest(doctest.DocTestSuite(routing))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
