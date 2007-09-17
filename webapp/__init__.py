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

"""A modern, light-weight Python web-application framework."""

__all__ = ['app']
__docformat__ = 'restructuredtext en'
__version__ = __import__('pkg_resources').get_distribution('Webapp').version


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
