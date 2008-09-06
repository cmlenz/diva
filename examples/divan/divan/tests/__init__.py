# -*- coding: utf-8 -*-

import unittest

def suite():
    from divan.tests import comments, model, publish

    suite = unittest.TestSuite()
    suite.addTest(comments.suite())
    suite.addTest(model.suite())
    suite.addTest(publish.suite())
    return suite

if __name__ == '__main__':
    unittest.main(defaultTest='suite')
