# -*- coding: utf-8 -*-

import doctest
import unittest

from genshi.input import HTML

from divan import publish
from divan.model import Post


class UtilsTestCase(unittest.TestCase):

    def test_extract_summary(self):
        body = u'''<p>Here we go <em>again</em>.</p>
        <ul>
          <li>A list</li>
          <li>item</li>
         </ul>
        <p>And another para</p>.'''
        self.assertEqual('Here we go again.',
                         publish._extract_summary(body))

    def test_make_slug_with_whitespace(self):
        self.assertEqual('foo-bar', publish._make_slug('Foo bar'))

    def test_make_slug_with_nonascii(self):
        self.assertEqual('internationalization',
                         publish._make_slug(u'Iñtërnâtiônàlizätiön'))

    def test_parse_entry(self):
        body = u'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
        <entry xmlns="http://www.w3.org/2005/Atom">
            <title type="text">Test</title>
            <content type="html" xml:space="preserve">
                <![CDATA[<p>Testing published versus draft. This is a draft.</p>]]>
            </content>
            <app:control xmlns:app='http://www.w3.org/2007/app'>
                <app:draft>yes</app:draft>
            </app:control>
            <generator url="http://www.red-sweater.com/marsedit/">MarsEdit</generator>
        </entry>'''
        entry = publish._parse_entry(body)
            self.assertEqual('Test', entry['title'])
        self.assertEqual('<p>Testing published versus draft. This is a draft.</p>',
                         entry['content'])
        self.assertEqual(True, entry['draft'])

    def test_split_body_extended(self):
        body = u'''<p>Foo bar</p>
        <hr id="more" />
        <p>And here's the extended text.</p>
        '''
        self.assertEqual(('<p>Foo bar</p>',
                          "<p>And here's the extended text.</p>"),
                         publish._split_body_extended(HTML(body)))

    def test_split_body_extended_no_separator(self):
        body = u'<p>Foo bar</p>'
        self.assertEqual(('<p>Foo bar</p>', ''),
                          publish._split_body_extended(HTML(body)))


def suite():
    suite = unittest.TestSuite()
    suite.addTest(unittest.makeSuite(UtilsTestCase, 'test'))
    return suite


if __name__ == '__main__':
    unittest.main(defaultTest='suite')
