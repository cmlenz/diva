# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webapp.core import Application
from webapp.testing import Testbed


class ApplicationTestCase(unittest.TestCase):
    pass


def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(Application.__module__))
    suite.addTest(unittest.makeSuite(ApplicationTestCase, 'test'))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
