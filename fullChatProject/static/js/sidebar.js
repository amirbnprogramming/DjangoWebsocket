document.addEventListener('DOMContentLoaded', function () {
    const toggleButton = document.getElementById('toggle-sidebar');
    const toggleIcon = document.getElementById('toggle-icon');
    const sidebar = document.getElementById('sidebar');

    // Ensure sidebar starts hidden
    sidebar.classList.add('sidebar-hidden');
    sidebar.classList.remove('sidebar-visible');

    // Toggle sidebar on button click
    toggleButton.addEventListener('click', function (e) {
        e.stopPropagation(); // Prevent click from bubbling to document
        sidebar.classList.toggle('sidebar-hidden');
        sidebar.classList.toggle('sidebar-visible');
        toggleIcon.innerHTML = sidebar.classList.contains('sidebar-hidden')
            ? `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>`
            : `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7"></path>`;
        toggleButton.classList.toggle('toggle-button-hidden', !sidebar.classList.contains('sidebar-hidden'));
    });

    // Close sidebar when clicking outside (anywhere except sidebar and toggle button)
    document.addEventListener('click', function (e) {
        if (
            !sidebar.contains(e.target) &&
            !toggleButton.contains(e.target) &&
            !sidebar.classList.contains('sidebar-hidden') &&
            !e.target.closest('.modal-overlay.active') // Ignore clicks on active modals
        ) {
            sidebar.classList.add('sidebar-hidden');
            sidebar.classList.remove('sidebar-visible');
            toggleIcon.innerHTML = `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path>`;
            toggleButton.classList.remove('toggle-button-hidden');
        }
    });

    // Prevent sidebar clicks from closing it
    sidebar.addEventListener('click', function (e) {
        e.stopPropagation(); // Prevent sidebar clicks from bubbling to document
    });
});