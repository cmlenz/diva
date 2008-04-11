# -*- coding: utf-8 -*-
#
# Copyright (C) 2007-2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""A modern, light-weight Python web-application framework."""

__all__ = ['app']
__docformat__ = 'restructuredtext en'
try:
    __version__ = __import__('pkg_resources').get_distribution('Webapp').version
except ImportError:
    __version__ = None


class ApplicationProxy(object):
    __slots__ = []

    def __getattr__(self, name):
        from webapp.core import Application
        if Application._instance is None:
            raise Exception('No current application instance')
        return getattr(Application._instance, name)


app = ApplicationProxy()
"""The global `Application` object."""

del ApplicationProxy
