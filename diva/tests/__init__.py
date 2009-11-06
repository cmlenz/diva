# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

import logging
import unittest

def suite():
    from diva.tests import auth, core, errors, forms, http, routing, \
                           session, templating, util

    logging.basicConfig()

    suite = unittest.TestSuite()
    suite.addTest(auth.suite())
    suite.addTest(core.suite())
    suite.addTest(errors.suite())
    suite.addTest(forms.suite())
    suite.addTest(http.suite())
    suite.addTest(routing.suite())
    suite.addTest(session.suite())
    suite.addTest(templating.suite())
    suite.addTest(util.suite())
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
