# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import unittest

def suite():
    from webapp.ui.tests import datagrid, helpers, notification, paging

    suite = unittest.TestSuite()
    suite.addTest(datagrid.suite())
    suite.addTest(helpers.suite())
    suite.addTest(notification.suite())
    suite.addTest(paging.suite())

    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
