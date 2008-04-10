# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webob.exc import HTTPMovedPermanently

from webapp import app
from webapp.core import Application
from webapp.testing import with_environ


class ApplicationTestCase(unittest.TestCase):

    @with_environ(path_info='/blog/2007')
    def test_redirect_trailing_slash(self):
        def view_year_archive(): pass
        app.routing.add('/blog/{year:\d+}/', view_year_archive,
                        name='view_year_archive')
        self.assertRaises(HTTPMovedPermanently, app._dispatch,
                          app.ctxt.request, app.ctxt.response)


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(Application.__module__))
    suite.addTest(unittest.makeSuite(ApplicationTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
