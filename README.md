# Diva

Diva is a small Python 2 web framework built on WSGI, Genshi, Babel and WebOb.
It powered [Christopher Lenz’s blog](https://cmlenz.net/archives/2008/08/view-source/)
and a pastebin called Scratchpad.

**Historical archive, 2007–2011.** The framework and its examples are unmaintained.
The examples use development settings and sample secrets. Do not deploy them.

## Examples

| Application | Source | Guide |
| --- | --- | --- |
| Hello World | [A minimal application](examples/helloworld/) | [Running the example](docs/HelloWorld.md) |
| Geddit | [A news site using SQLite](examples/geddit/) | [Database setup](docs/Geddit.md) |
| Divan | [The blog application](examples/divan/) | [Setup and configuration](docs/Divan.md) |
| Scratchpad | [A pastebin using CouchDB and Pygments](examples/scratchpad/) | [CouchDB views](docs/Scratchpad.md) |

## Documentation

These guides come from the original Trac wiki. Some describe earlier versions of
Diva. Links to API documentation lead to the corresponding Python modules.

- [Application Object](docs/ApplicationObject.md)
- [Request Handlers](docs/RequestHandlers.md)
- [URL Routing and Generation](docs/UrlRouting.md)
- [Form Processing](docs/FormProcessing.md)
- [Session State](docs/SessionState.md)
- [Authentication and Authorization](docs/AuthFramework.md)
- [Internationalization and Localization](docs/I18nAndL10n.md)
- [Request Filters](docs/RequestFilters.md)
- [Error Pages and Debugging Tools](docs/ErrorHandling.md)
- [Configuration Options](docs/ConfigOptions.md)
- [Development Server](docs/DevelopmentServer.md)
- [FirePHP](docs/FirePHP.md)

## Big Fat Warning

*Adapted from the original project homepage, June 2011*

The name *Diva* was chosen for its negative connotation (but also as an homage to a certain popular web framework for Ruby). [Wikipedia](https://en.wikipedia.org/wiki/Diva) described it this way.

> The term is often used with a negative connotation. This derives from the implication that a star who is a "diva" is arrogant, difficult to work with, high-maintenance, manipulative, fussy, highly strung, privileged and demanding. He or she does not believe the law and accepted rules of courtesy apply to him or her.

Seriously, **you probably don't want to be using this**. It's a sandbox where I play with various ideas for modern web application development. Specifically, it doesn't make it easy to use a different template engine, it doesn't help you connect to a relational database (or any kind of database, for that matter), it doesn't provide an automatic admin interface or even scaffolding, it doesn't have fancy reusable widgets, and so on. And it's probably never going to do or have those things.

Also, I will be changing things, sometimes radically, without paying attention to preserving backwards compatibility.

So why am I releasing this code in the first place? Because I don't like keeping spare time code to myself, and because it might serve as inspiration for others. After all I do think Diva is a fairly elegant and beautiful framework that is worth checking out, even though it still has some rough edges.

## History and license

The Git history preserves Subversion revisions r1–r265, including the experimental
authentication branch and its merge into trunk. Each imported commit records its
original revision number. The last source change was on July 1, 2011.

Diva is distributed under the [BSD license](COPYING).
