# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from diva import app, errors
from diva.routing import redirect_to
from diva.testing import with_app, with_environ


class ErrorFilterTestCase(unittest.TestCase):

    @with_environ()
    def test_redirect_after_set_cookie(self):
        def test_handler(request, response, *args):
            response.set_cookie('test', 'foobar', max_age=42)
            redirect_to('/somewhere')

        request = app.ctxt.request
        response = app.ctxt.response
        retval = errors.error_filter(request, response, iter([test_handler]))

        assert 'Location' in response.headers
        assert 'Set-Cookie' in response.headers


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(errors))
    suite.addTest(unittest.makeSuite(ErrorFilterTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
