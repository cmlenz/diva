(function($) {
  $.fn.highlightText = function(regex, className) {
  	function highlight(node) {
  		if (node.nodeType == 3) { // Node.TEXT_NODE
  			var val = node.nodeValue,
  				parent = node.parentNode,
  				offset = 0,
  				result;
  			while ((result = regex.exec(val)) != null) {
  				var b = document.createElement("b");
  				b.appendChild(document.createTextNode(result[0]));
  				var rest = parent.insertBefore(document.createTextNode(val.substr(regex.lastIndex)), node.nextSibling);
  				parent.insertBefore(b, rest);
  				node.nodeValue = val.substring(offset, result.index);
  				offset = regex.lastIndex;
  				node = rest;
  			}
  		} else if (!$(node).is(":input")) {
  			$.each(node.childNodes, function() { highlight(this) });
  		}
  	}
  	return this.each(function() { highlight(this) });
  }

  $(function() {
  	var searchable = $(".searchable");
  	if (!searchable.length) return;

  	function getSearchTerms(url) {
  		if (url.indexOf("?") == -1) return [];
  		var params = url.substr(url.indexOf("?") + 1).split("&");
  		for (var p in params) {
  			var param = params[p].split("=");
  			if (param.length < 2) continue;
  			if (param[0] == "q" || param[0] == "p") { // q= for Google, p= for Yahoo
  				var query = decodeURIComponent(param[1].replace(/\+/g, " "));
  				if (query[0] == "!") query = query.slice(1);
  				var terms = [];
  				$.each(query.split(/(".*?")|('.*?')|(\s+)/), function(idx, term) {
  					if (term) {
  						term = term.replace(/^\s+$/, "");
  						if (term.length) {
  							terms.push(term.replace(/^['"]/, "").replace(/['"]$/, ""));
  						}
  					}
  				});
  				return terms;
  			}
  		}
  		return [];
  	}

  	var terms = getSearchTerms(document.URL);
  	if (!terms.length) {
  		terms = getSearchTerms(document.referrer);
  	}
  	if (terms.length) {
  		var re = new RegExp("(\\b" + terms.join("\\b|\\b") + "\\b)", "ig")
  		searchable.highlightText(re, "searchword");
  	}
  });

})(jQuery);
