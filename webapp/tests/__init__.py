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

import unittest

def suite():
    from webapp.tests import core, http, routing, utils, validation
    from webapp.ui import tests as ui

    suite = unittest.TestSuite()
    suite.addTest(core.suite())
    suite.addTest(http.suite())
    suite.addTest(routing.suite())
    suite.addTest(ui.suite())
    suite.addTest(utils.suite())
    suite.addTest(validation.suite())

    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
