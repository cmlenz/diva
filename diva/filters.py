# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

def compare_filters(filter1, filter2):
    if any(req for req in filter2.requires if req == filter1.provides):
        return -1
    if any(req for req in filter1.requires if req == filter2.provides):
        return 1
    return cmp(len(filter1.requires), len(filter2.requires))

def register(provides, requires=()):
    """Decorator for registering a request filter.
    
    Request filter registration is used for determining the appropriate order
    for request filters based on their dependencies.
    
    :param provides: a string identifying the service provided by the filter
    :param requires: a string, or a sequence of strings, identifying services
                     this filter depends on for proper operation
    """
    if not isinstance(requires, (list, tuple)):
        requires = (requires,)

    def decorate(func):
        func.requires = tuple(requires)
        func.provides = provides
        return func

    return decorate
