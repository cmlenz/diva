# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from diva import app
from diva import forms
from diva.testing import get_response_cookies, with_environ
from genshi import Stream
from genshi.input import HTML
from webob.exc import HTTPForbidden


class FormFilterTestCase(unittest.TestCase):

    @with_environ()
    def test_set_form_token_cookie(self):
        def test_handler(request, response, *args):
            response.content_type = 'text/html'
            return Stream([])

        request = app.ctxt.request
        response = app.ctxt.response
        forms.form_filter(request, response, iter([test_handler]))

        cookies = get_response_cookies(response)
        assert cookies is not None, 'No response cookies set'
        assert 'form_token' in cookies, 'No form_token in response cookies'
        self.assertEqual(24, len(cookies['form_token'].value))

    @with_environ(method='POST',
                  body='bar=Test&__token__=bbb052d1185e734dad895f45',
                  content_type='application/x-www-form-urlencoded',
                  headers={'Cookie': 'form_token=bbb052d1185e734dad895f45'})
    def test_check_form_token_cookie(self):
        called = [False]
        def test_handler(request, response, *args):
            called[0] = True

        request = app.ctxt.request
        response = app.ctxt.response
        forms.form_filter(request, response, iter([test_handler]))

        assert called[0], 'Request handler not invoked'

    @with_environ(method='POST',
                  body='bar=Test&__token__=bbb052d1185e734dad895f45',
                  content_type='application/x-www-form-urlencoded')
    def test_check_form_token_cookie_missing_cookie(self):
        called = [False]
        def test_handler(request, response, *args):
            called[0] = True

        request = app.ctxt.request
        response = app.ctxt.response
        try:
            forms.form_filter(request, response, iter([test_handler]))
            self.fail('Excepted HTTPForbidden exception')
        except HTTPForbidden:
            assert not called[0], 'Request handler invoked'

    @with_environ(method='POST', body='bar=Test',
                  content_type='application/x-www-form-urlencoded',
                  headers={'Cookie': 'form_token=bbb052d1185e734dad895f45'})
    def test_check_form_token_cookie_missing_value(self):
        called = [False]
        def test_handler(request, response, *args):
            called[0] = True

        request = app.ctxt.request
        response = app.ctxt.response
        try:
            forms.form_filter(request, response, iter([test_handler]))
            self.fail('Excepted HTTPForbidden exception')
        except HTTPForbidden:
            assert not called[0], 'Request handler invoked'


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(forms))
    suite.addTest(unittest.makeSuite(FormFilterTestCase, 'test'))
    return suite


if __name__ == '__main__':
    unittest.main(defaultTest='suite')
