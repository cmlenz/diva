# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from diva import app, templating
from diva.templating import output, render
from diva.testing import with_environ


class RenderOutputTestCase(unittest.TestCase):

    @with_environ()
    def test_no_stream_mimetype(self):
        @output(mimetype='text/plain')
        def func():
            return 'Foo'
        self.assertEqual('Foo', func())
        response = app.ctxt.response
        self.assertEqual('text/plain', response.content_type)

    @with_environ()
    def test_no_stream_mimetype_encoding(self):
        @output(mimetype='text/plain', encoding='iso-8859-1')
        def func():
            return 'Foo'
        self.assertEqual('Foo', func())
        response = app.ctxt.response
        self.assertEqual('text/plain', response.content_type)
        self.assertEqual('iso-8859-1', response.charset)

    @with_environ()
    def test_no_stream_mimetype_manual(self):
        @output(encoding='utf-8')
        def func(request, response):
            response.content_type = 'text/xml'
            return '<x>Foo</x>'
        response = app.ctxt.response
        self.assertEqual('<x>Foo</x>', func(app.ctxt.request, response))
        self.assertEqual('text/xml', response.content_type)

    @with_environ()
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
