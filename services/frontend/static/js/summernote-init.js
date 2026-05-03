document.addEventListener('DOMContentLoaded', function() {
  const editors = document.querySelectorAll('.summernote-editor');
  
  editors.forEach(function(editor) {
    $(editor).summernote({
      height: 200,
      placeholder: editor.getAttribute('placeholder') || 'Write your content here...',
      tabsize: 2,
      toolbar: [
        ['font', ['bold', 'italic', 'underline', 'strikethrough', 'clear']],
        ['para', ['ul', 'ol']],
        ['insert', ['link']],
      ],
      callbacks: {
        onInit: function() {
          $(this).next('.note-editor').find('.note-editable').css({
            'font-family': 'inherit',
            'font-size': '1rem'
          });
        }
      }
    });
  });
});

function initSummernoteOn(selector) {
  $(selector).summernote({
    height: 200,
    tabsize: 2,
    toolbar: [
      ['font', ['bold', 'italic', 'underline', 'strikethrough', 'clear']],
      ['para', ['ul', 'ol']],
      ['insert', ['link']],
    ],
  });
}
