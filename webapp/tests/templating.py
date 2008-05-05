# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webapp import app, templating
from webapp.templating import output, render
from webapp.testing import with_environ


class RenderOutputTestCase(unittest.TestCase):

    def test_no_stream_mimetype(self):
        @output(mimetype='text/plain')
        def func():
            return 'Foo'
        self.assertEqual('Foo', func())
        response = app.ctxt.response
        self.assertEqual('text/plain', response.content_type)

    def test_no_stream_mimetype_encoding(self):
        @output(mimetype='text/plain', encoding='iso-8859-1')
        def func():
            return 'Foo'
        self.assertEqual('Foo', func())
        response = app.ctxt.response
        self.assertEqual('text/plain', response.content_type)
        self.assertEqual('iso-8859-1', response.charset)

    def test_stream_without_template_name(self):
        @output()
        def func():
            return render()
        self.assertRaises(AssertionError, func)


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(RenderOutputTestCase, 'test'))
    suite.addTest(doctest.DocTestSuite(templating))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
