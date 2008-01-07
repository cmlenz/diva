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

import doctest
import unittest

from webapp import routing
from webapp.routing import Routing


class RoutingTestCase(unittest.TestCase):

    def test_multi_arg_match(self):
        def view_post():
            pass
        map = Routing()
        map.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                name='view_post')
        func, params = map.match('/blog/2007/04/routing-test')
        self.assertEqual(func, view_post)
        self.assertEqual({'year': 2007, 'month': 4, 'slug': 'routing-test'}, params)

    def test_multi_arg_generate(self):
        def view_post():
            pass
        map = Routing()
        map.add('/blog/{year:\d+}/{month:\d+}/{slug}', view_post,
                name='view_post')
        path = map.generate(view_post, 2007, 4, 'routing-test')


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(RoutingTestCase, 'test'))
    suite.addTest(doctest.DocTestSuite(routing))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
