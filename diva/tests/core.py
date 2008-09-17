# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webob.exc import HTTPMovedPermanently, HTTPNotFound

from diva import app
from diva.core import Application
from diva.testing import with_environ


class ApplicationTestCase(unittest.TestCase):

    @with_environ(path_info='/blog/2007')
    def test_redirect_trailing_slash(self):
        def test_handler(): pass
        app.routing.add('/blog/{year:\d+}/', test_handler)
        self.assertRaises(HTTPMovedPermanently, app._dispatch,
                          app.ctxt.request, app.ctxt.response)

    @with_environ(path_info='/blog/2007')
    def test_redirect_trailing_slash_nomatch(self):
        def test_handler(): pass
        app.routing.add('/blog/', test_handler)
        self.assertRaises(HTTPNotFound, app._dispatch,
                          app.ctxt.request, app.ctxt.response)


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(Application.__module__))
    suite.addTest(unittest.makeSuite(ApplicationTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
