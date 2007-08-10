# -*- coding: utf-8 -*-
#
# Copyright (C) 2007 Edgewall Software
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution. The terms
# are also available at http://webapp.edgewall.org/wiki/License.
#
# This software consists of voluntary contributions made by many
# individuals. For the exact contribution history, see the revision
# history and logs, available at http://webapp.edgewall.org/log/.

import doctest
import unittest

from webapp.core import Application
from webapp.testing import Testbed


class ApplicationTestCase(unittest.TestCase):

    def test_initialization(self):
        testbed = Testbed()
        testbed.get('/')


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(Application.__module__))
    suite.addTest(unittest.makeSuite(ApplicationTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
