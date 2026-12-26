# Scratchpad

Scratchpad is a simple “nopaste” service that is [included](../examples/scratchpad) with Diva as an example application.

It uses [CouchDB](http://incubator.apache.org/couchdb/) (via the [CouchDB-Python](http://code.google.com/p/couchdb-python/) library) for storage, and [Pygments](http://pygments.org/) for syntax highlighting.

## CouchDB Views


All views are in Javascript.

### `_design/snippets`

#### `by_author`
```javascript
function(doc) {
  if (doc.author) {
    emit([doc.author, doc.time], {
      title: doc.title,
      author: doc.author,
      time: doc.time,
      mimetype: doc.mimetype,
      description: doc.description,
      num_comments: doc.comments ? doc.comments.length : 0
    });
  }
}
```

#### `by_time`
```javascript
function(doc) {
  emit([doc.time, doc.title], {
    title: doc.title, author: doc.author, time: doc.time,
    mimetype: doc.mimetype, description: doc.description,
    num_comments: doc.comments ? doc.comments.length : 0
  });
}
```

#### `by_type`
```javascript
function(doc) {
  emit([doc.mimetype, doc.time], {
    title: doc.title, author: doc.author, time: doc.time,
    mimetype: doc.mimetype, description: doc.description,
    num_comments: doc.comments ? doc.comments.length : 0
  })
}
```
