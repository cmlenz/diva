# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import doctest
import unittest

from webapp.ui import notification

def suite():
    suite = unittest.TestSuite()
    suite.addTest(doctest.DocTestSuite(notification))
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
