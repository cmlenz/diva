# -*- coding: utf-8 -*-

import doctest
import unittest

from divan import comments


def suite():
    suite = unittest.TestSuite()
    return suite


if __name__ == '__main__':
    unittest.main(defaultTest='suite')
