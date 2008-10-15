# -*- coding: utf-8 -*-
#
# Copyright (C) 2008 Christopher Lenz
# All rights reserved.
#
# This software is licensed as described in the file COPYING, which
# you should have received as part of this distribution.

"""Simple development server."""

import logging
from optparse import OptionParser
import os
import select
from SocketServer import ThreadingMixIn
import sys
try:
    import thread
except ImportError:
    import dummy_thread as thread
import time
try:
    from wsgiref.simple_server import make_server, WSGIRequestHandler, \
                                      WSGIServer
except ImportError:
    WSGIServer = None

__all__ = ['serve', 'watch_file']
__docformat__ = 'restructuredtext en'

log = logging.getLogger('diva.server')

RELOAD_INTERVAL = 2


if WSGIServer:

    class DevServer(ThreadingMixIn, WSGIServer):
        pass

    class DevRequestHandler(WSGIRequestHandler):
        def address_string(self):
            return self.client_address[:2][0]
        def log_request(self, code='-', size='-'):
            log.info('Handled request "%s" from %s -> %s',
                     self.requestline, self.address_string(), code)
        def log_error(self, format, *args):
            log.error(format, *args)
        def log_message(self, format, *args):
            log.info(format, *args)


def main(app, host='127.0.0.1', port=8080, auto_reload=False,
         log_level=logging.INFO, **config):
    """Command-line entry point for running an application on a standalone
    development server.
    
    :param app: the application object to run
    :param host: the default host name or IP address to listen to
    :param port: the default port to bind to
    :param auto_reload: whether the server should be automatically restarted
                        when a source file is modified
    :param log_level: the default log level
    :param config: configuration variables to set on the application
    """
    parser = OptionParser('usage: %prog [options]')
    parser.add_option('-O', dest='config', action='append',
                      metavar='name=value', help='set a configuration option')
    parser.add_option('-r', '--auto-reload', dest='auto_reload',
                      action='store_true',
                      help='automatically restart after code changes '
                           '(default off)')
    parser.add_option('--validate', dest='validate', action='store_true',
                      help='Enable validation checks for WSGI conformance')

    group = parser.add_option_group('Network')
    group.add_option('-b', '--host', dest='host',
                     help='hostname or IP address to bind to (default '
                          '%default)')
    group.add_option('-p', '--port', dest='port', type='int',
                     help='port number to listen to (default %default)')
    group.add_option('-z', '--zeroconf', dest='zeroconf', action='store_true',
                     help='advertise server over zeroconf (Bonjour or Avahi)')

    group = parser.add_option_group('Authentication')
    group.add_option('-B', '--basic', dest='basic_file', metavar='FILE',
                     help='path to an unencrypted password file to use for '
                          'basic authentication')
    group.add_option('-D', '--digest', dest='digest_file', metavar='FILE',
                     help='path to a htdigest file to use for authentication')
    group.add_option('--realm', dest='realm',
                     help='name of the authentication realm '
                          '(default "%default")')
    group.add_option('--protect', dest='protect_paths', metavar='PATH',
                     action='append',
                     help='path(s) to protect by authentication')

    group = parser.add_option_group('Logging')
    group.add_option('-v', '--verbose', action='store_const', dest='log_level',
                     const=logging.DEBUG, help='print as much as possible')
    group.add_option('-q', '--quiet', action='store_const', dest='log_level',
                     const=logging.WARN, help='print as little as possible')
    group.add_option('--dump-headers', action='store_true',
                     dest='dump_headers',
                     help='print HTTP request and response headers')

    parser.set_defaults(host=host, port=port, auto_reload=auto_reload,
                        protect_paths=[], realm=type(app).__name__,
                        log_level=log_level, config=[], dump_headers=False,
                        validate=False, zeroconf=False)
    options, args = parser.parse_args()
    if args:
        parser.error('incorrect number of arguments')

    config = config.copy()
    for option in options.config:
        name, value = option.split('=')
        config[name.strip()] = value.strip()

    serve(app, host=options.host, port=options.port,
          auto_reload=options.auto_reload, log_level=options.log_level,
          basic_file=options.basic_file, digest_file=options.digest_file,
          realm=options.realm, protect_paths=options.protect_paths,
          dump_headers=options.dump_headers, validate=options.validate,
          zeroconf=options.zeroconf, **config)


def serve(app, host='127.0.0.1', port=8080, auto_reload=False,
          log_level=logging.INFO, basic_file=None, digest_file=None,
          realm=None, protect_paths=None, dump_headers=False, validate=False,
          zeroconf=False, **config):
    """Run an application on the standalone development server.
    
    :param app: the application object to run
    :param host: the host name or IP address to listen to
    :param port: the port to bind to
    :param auto_reload: whether the server should be automatically restarted
                        when a source file is modified
    :param log_level: the log level
    :param basic_file: path to basic auth file
    :param digest_file: path to digest auth file
    :param realm: the authentication realm
    :param protect_paths: the paths to protected by authentication
    :param dump_headers: whether to log request and response headers
    :param validate: whether WSGI conformance validation should be enabled
    :param zeroconf: whether the server should be advertised over Zeroconf
    :param config: configuration variables to set on the application
    """
    # Set up logging
    logging.root.setLevel(logging.DEBUG)
    console = logging.StreamHandler()
    console.setLevel(log_level)
    console.setFormatter(
        logging.Formatter('[%(levelname)s] %(name)s: %(message)s')
    )
    logging.root.addHandler(console)
    try:
        from diva.ext.firephp import FirePHPHandler
        firephp = FirePHPHandler()
        firephp.setLevel(logging.DEBUG)
        logging.root.addHandler(firephp)
    except ImportError, e:
        pass

    app.config.update(config)

    def _serve():
        log.info('Serving %r on %s:%s', app, host, port)
        if zeroconf:
            _start_zeroconf(type(app).__name__, port)

        if basic_file:
            from diva.ext.wsgiauth import BasicAuthMiddleware
            wrapper = BasicAuthMiddleware(app, basic_file, realm,
                                          paths=protect_paths)
        elif digest_file:
            from diva.ext.wsgiauth import DigestAuthMiddleware
            wrapper = DigestAuthMiddleware(app, digest_file, realm,
                                           paths=protect_paths)
        else:
            wrapper = app

        if dump_headers:
            from diva.ext.wsgidump import DumpHeadersMiddleware
            wrapper = DumpHeadersMiddleware(wrapper)

        if validate:
            from wsgiref.validate import validator
            wrapper = validator(wrapper)

        server = make_server(host, port, wrapper, server_class=DevServer,
                             handler_class=DevRequestHandler)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            log.info('Server stopped by keyboard interrupt.')

    if auto_reload:
        _start_with_reloader(_serve)
    else:
        _serve()


_FILES = []


def watch_file(filename):
    """Add the given path to the list of files that cause the server to
    restart when a modification is detected.
    
    :param filename: absolute path to the file
    """
    _FILES.append(filename)


def _reloader_thread():
    """When this function is run from the main thread, it will force other
    threads to exit when any modules currently loaded change.
    """
    mtimes = {}
    while True:
        files = _FILES + filter(None, [getattr(module, '__file__', None)
                                       for module in sys.modules.values()])
        for filename in files:
            while not os.path.isfile(filename): # Probably in an egg or zip file
                filename = os.path.dirname(filename)
                if not filename:
                    break
            if not filename: # Couldn't map to physical file, so just ignore
                continue

            if filename.endswith('.pyc') or filename.endswith('.pyo'):
                filename = filename[:-1]

            if not os.path.isfile(filename):
                # Compiled file for non-existant source
                continue

            mtime = os.stat(filename).st_mtime
            if filename not in mtimes:
                mtimes[filename] = mtime
                continue
            if mtime > mtimes[filename]:
                log.warn('Detected modification of %s, restarting.', filename)
                sys.exit(3)
        time.sleep(RELOAD_INTERVAL)


def _restart_with_reloader():
    while True:
        args = [sys.executable] + sys.argv
        if sys.platform == 'win32':
            args = ['"%s"' % arg for arg in args]
        new_environ = os.environ.copy()
        new_environ['RUN_MAIN'] = 'true'

        # This call reinvokes ourself and goes into the other branch of main as
        # a new process.
        exit_code = os.spawnve(os.P_WAIT, sys.executable, args, new_environ)
        if exit_code != 3:
            return exit_code


def _start_with_reloader(func, *args, **kwargs):
    """Run the given function and restart any time modules are changed."""
    if os.environ.get('RUN_MAIN'):
        # Lanch the actual program as a child thread
        thread.start_new_thread(func, args, kwargs)
        try:
            # Now wait for a file modification and quit
            _reloader_thread()
        except KeyboardInterrupt:
            pass
    else:
        # Initial invocation just waits around restarting this executable
        try:
            sys.exit(_restart_with_reloader())
        except KeyboardInterrupt:
            pass


def _start_zeroconf(name, port):
    try:
        from pybonjour import DNSServiceConstructFullName, \
                              DNSServiceRegister, DNSServiceProcessResult
    except ImportError, e:
        log.warn('pybonjour not found, zeroconf disabled', exc_info=True)
        return

    def _register():
        def _callback(sdref, flags, error, name, regtype, domain):
            log.debug('Registered service %s',
                      DNSServiceConstructFullName(name, regtype, domain))
        sdref = DNSServiceRegister(name=name, regtype='_http._tcp',
                                   port=port, callBack=_callback)
        try:
            try:
                while 1:
                    ready = select.select([sdref], [], [])
                    if sdref in ready[0]:
                        DNSServiceProcessResult(sdref)
            except KeyboardInterrupt:
                pass
        finally:
            sdref.close()

    thread.start_new_thread(_register, ())
