# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import unittest

def suite():
    from webapp.tests import core, forms, http, routing, templating, utils
    from webapp.ui import tests as ui

    suite = unittest.TestSuite()
    suite.addTest(core.suite())
    suite.addTest(forms.suite())
    suite.addTest(http.suite())
    suite.addTest(routing.suite())
    suite.addTest(templating.suite())
    suite.addTest(ui.suite())
    suite.addTest(utils.suite())

    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
