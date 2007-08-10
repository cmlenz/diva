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

from paste.registry import StackedObjectProxy

__all__ = ['app', 'config']
__docformat__ = 'restructuredtext en'
__version__ = __import__('pkg_resources').get_distribution('Webapp').version

app = StackedObjectProxy(None, name='Application')
"""The current `Application` object."""

config = StackedObjectProxy({}, name='Configuration')
"""The current global configuration dictionary."""

log = StackedObjectProxy(None, name='Logger')
"""The global application-level logger."""
