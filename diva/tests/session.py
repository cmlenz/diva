# -*- coding: utf-8 -*-
#
# Copyright (C) 2009 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import logging
import unittest

from diva import app, session
from diva.session import session_filter
from diva.testing import get_response_cookies, with_app, with_environ


class CodecTestCase(unittest.TestCase):

    def test_unicode(self):
        encoded = session.encode({'foo': u'Iñtërnâtiônàlizætiøn'}, 'secretkey')
        self.assertEqual({'foo': u'Iñtërnâtiônàlizætiøn'},
                         session.decode(encoded, 'secretkey'))

    def test_pickling(self):
        from datetime import date
        obj = date(2009, 11, 6)
        encoded = session.encode({'foo': obj}, 'secretkey')
        self.assertEqual({'foo': obj}, session.decode(encoded, 'secretkey'))


class SessionFilterTestCase(unittest.TestCase):

    @with_app(session_cookie_name='session', session_secret='secret')
    @with_environ()
    def test_cookie_set(self):
        def test_handler(request, response, *args):
            session.set('foo', 1)
            return ''

        request = app.ctxt.request
        response = app.ctxt.response
        session_filter(request, response, iter([test_handler]))

        cookies = get_response_cookies(response)
        self.assertEqual('gAJ9cQFVA2Zvb3ECSwFzLmt+yWbp/sY8UXbAKnmCyYk=',
                         cookies['session'].value)

    @with_app(session_cookie_name='session', session_secret='secret')
    @with_environ(headers={'Cookie': 'session=gAJ9cQFVA2Zvb3ECSwFzLmt+yWbp/sY8UXbAKnmCyYk='})
    def test_cookie_change(self):
        def test_handler(request, response, *args):
            self.assertEqual(1, session.get('foo'))
            session.set('foo', 2)
            return ''

        request = app.ctxt.request
        response = app.ctxt.response
        session_filter(request, response, iter([test_handler]))

        cookies = get_response_cookies(response)
        self.assertEqual('gAJ9cQFVA2Zvb3ECSwJzLlOEStaTsBMnkDCkyJqALYo=',
                         cookies['session'].value)


    @with_app(session_cookie_name='session', session_secret='secret')
    @with_environ(headers={'Cookie': 'session=INVALID='})
    def test_invalid_cookie(self):
        def test_handler(request, response, *args):
            return ''

        request = app.ctxt.request
        response = app.ctxt.response
        session_filter(request, response, iter([test_handler]))

        self.assertEqual({}, app.ctxt.session)


def suite():
    logging.basicConfig()

    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(CodecTestCase, 'test'))
    suite.addTest(unittest.makeSuite(SessionFilterTestCase, 'test'))
    suite.addTest(doctest.DocTestSuite(session))
    return suite


if __name__ == '__main__':
    unittest.main(defaultTest='suite')
