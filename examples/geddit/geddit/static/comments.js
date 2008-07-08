function loadCommentForm(a, url) {
	$.get(url, {}, function(html) {
		var form = a.hide().parent().after(html).next();
		function closeForm() {
			form.slideUp("fast", function() { a.fadeIn(); form.remove() });
			return false;
		}
		function initForm() {
			form.find("input[@name='cancel']").click(closeForm);
			form.submit(function() {
				var data = form.find("input[@type!='submit'], textarea").serialize();
				$.post(url, data, function(html) {
					var elem = $(html).get(0);
					if (/form/i.test(elem.tagName)) {
						form.after(elem).remove();
						form = $(elem);
						initForm();
					} else {
						if ($("ul.comments").length == 0) {
							a.parent().before('<ul class="comments"></ul>');
						}
						$("ul.comments").append($(elem));
						closeForm();
					}
				});
				return false;
			});
		}
		initForm();
	});
}
