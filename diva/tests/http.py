# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

from datetime import datetime, timedelta
import doctest
import unittest

from babel.util import UTC
from diva import app, http
from diva.testing import with_environ
from webob.exc import HTTPMethodNotAllowed, HTTPNotModified, \
                      HTTPPreconditionFailed


class FakeDatetime(object):
    def __init__(self, now=None):
        self.now = now
    def utcnow(self):
        return self.now


class AllowTestCase(unittest.TestCase):

    @with_environ(method='GET')
    def test_allow_get(self):
        @http.allow('GET')
        def handler(request, response):
            return 'Yo'
        handler(app.ctxt.request, app.ctxt.response)

    @with_environ(method='GET')
    def test_allow_post(self):
        @http.allow('POST')
        def handler(request, response):
            return 'Yo'
        try:
            handler(app.ctxt.request, app.ctxt.response)
            self.fail('Expected HTTPMethodNotAllowed exception')
        except HTTPMethodNotAllowed, e:
            response = app.ctxt.response
            self.assertEqual('POST', e.headers['Allow'])

    @with_environ(method='PUT')
    def test_allow_get_and_head(self):
        @http.allow('GET')
        def handler(request, response):
            return 'Yo'
        try:
            handler(app.ctxt.request, app.ctxt.response)
            self.fail('Expected HTTPMethodNotAllowed exception')
        except HTTPMethodNotAllowed, e:
            response = app.ctxt.response
            self.assertEqual('GET,HEAD', e.headers['Allow'])


class CachingTestCase(unittest.TestCase):

    @with_environ()
    def test_max_age(self):
        http.datetime = FakeDatetime(
            now = datetime(1994, 10, 29, 19, 43, 31, tzinfo=UTC)
        )
        response = app.ctxt.response
        http._add_caching_headers(response, max_age=timedelta(days=7),
                                  must_revalidate=True)
        self.assertEqual('must-revalidate; max-age=604800',
                         response.headers['Cache-Control'])
        self.assertEqual('Sat, 05 Nov 1994 19:43:31 GMT',
                         response.headers['Expires'])

    @with_environ()
    def test_vary_on(self):
        response = app.ctxt.response
        http._add_caching_headers(response, vary_on=['Authorization', 'Cookie'])
        self.assertEqual('Authorization,Cookie', response.headers['Vary'])


class MatchTestCase(unittest.TestCase):

    @with_environ(headers={'If-None-Match': '"foobar"'})
    def test_etag_get_match(self):
        try:
            http.match(etag='foobar')
            self.fail('Expected HTTPNotModified exception')
        except HTTPNotModified, e:
            response = app.ctxt.response
            self.assertEqual('"foobar"', response.etag)

    @with_environ(headers={'If-None-Match': '"foobar", "barfoo"'})
    def test_etag_get_match_multiple(self):
        try:
            http.match(etag='foobar')
            self.fail('Expected HTTPNotModified exception')
        except HTTPNotModified, e:
            response = app.ctxt.response
            self.assertEqual('"foobar"', response.etag)

    @with_environ(headers={'If-None-Match': '"barfoo"'})
    def test_etag_get_match_none(self):
        http.match(etag='foobar')
        response = app.ctxt.response
        self.assertEqual('"foobar"', response.etag)

    @with_environ(method='PUT', headers={'If-Match': '"foobar"'})
    def test_etag_put_match(self):
        http.match(etag='foobar')
        response = app.ctxt.response
        self.assertEqual('"foobar"', response.etag)

    @with_environ(method='PUT', headers={'If-Match': '"barfoo"'})
    def test_etag_put_match_none(self):
        try:
            http.match(etag='foobar')
            self.fail('Expected HTTPPreconditionFailed exception')
        except HTTPPreconditionFailed, e:
            response = app.ctxt.response
            self.assertEqual('"foobar"', response.etag)

    @with_environ(headers={
        'If-Modified-Since': 'Sat, 29 Oct 1994 19:43:31 GMT'
    })
    def test_modified_get_match(self):
        dt = datetime(1994, 10, 29, 19, 43, 31, tzinfo=UTC)
        try:
            http.match(last_modified=dt)
            self.fail('Expected HTTPNotModified exception')
        except HTTPNotModified, e:
            response = app.ctxt.response
            self.assertEqual(dt, response.last_modified)

    @with_environ(headers={
        'If-Modified-Since': 'Sat, 31 Oct 1996 20:11:05 GMT'
    })
    def test_modified_get_match_none(self):
        dt = datetime(1994, 10, 29, 19, 43, 31, tzinfo=UTC)
        http.match(last_modified=dt)
        response = app.ctxt.response
        self.assertEqual(dt, response.last_modified)

    @with_environ(method='PUT', headers={
        'If-Unmodified-Since': 'Sat, 29 Oct 1994 19:43:31 GMT'
    })
    def test_modified_put_match(self):
        dt = datetime(1994, 10, 29, 19, 43, 31, tzinfo=UTC)
        http.match(last_modified=dt)
        response = app.ctxt.response
        self.assertEqual(dt, response.last_modified)

    @with_environ(method='PUT', headers={
        'If-Unmodified-Since': 'Sat, 31 Oct 1996 20:11:05 GMT'
    })
    def test_modified_put_match_none(self):
        dt = datetime(1994, 10, 29, 19, 43, 31, tzinfo=UTC)
        try:
            http.match(last_modified=dt)
            self.fail('Expected HTTPPreconditionFailed exception')
        except HTTPPreconditionFailed, e:
            response = app.ctxt.response
            self.assertEqual(dt, response.last_modified)


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(http))
    suite.addTest(unittest.makeSuite(AllowTestCase, 'test'))
    suite.addTest(unittest.makeSuite(CachingTestCase, 'test'))
    suite.addTest(unittest.makeSuite(MatchTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
