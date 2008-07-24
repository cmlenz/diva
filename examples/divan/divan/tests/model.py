# -*- coding: utf-8 -*-

import doctest
import unittest

from divan.model import Post, Ping, Comment


class PostTestCase(unittest.TestCase):

    def test_make_slug_with_whitespace(self):
        post = Post(title='Foo bar')
        self.assertEqual('foo-bar', post._make_slug())

    def test_make_slug_with_nonascii(self):
        post = Post(title=u'Iñtërnâtiônàlizätiön')
        self.assertEqual('internationalization', post._make_slug())


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(PostTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
