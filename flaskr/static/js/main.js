// Professional Blog JavaScript

document.addEventListener('DOMContentLoaded', function () {
    // Initialize animations
    initAnimations();

    // Initialize form enhancements
    initFormEnhancements();

    // Initialize tooltips
    initTooltips();

    // Initialize smooth scrolling
    initSmoothScrolling();
});

function initAnimations() {
    // Add fade-in animation to cards
    const cards = document.querySelectorAll('.card');
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('fade-in');
            }
        });
    }, { threshold: 0.1 });

    cards.forEach(card => observer.observe(card));
}

function initFormEnhancements() {
    // Add loading state to form submissions
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function (e) {
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.classList.add('loading');
                submitBtn.disabled = true;
            }
        });
    });

    // Auto-resize textareas
    const textareas = document.querySelectorAll('textarea');
    textareas.forEach(textarea => {
        textarea.addEventListener('input', function () {
            this.style.height = 'auto';
            this.style.height = this.scrollHeight + 'px';
        });
    });
}

function initTooltips() {
    // Initialize Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

function initSmoothScrolling() {
    // Smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
}

// Image preview for file uploads
function previewImage(input, previewId) {
    if (input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = function (e) {
            const preview = document.getElementById(previewId);
            if (preview) {
                preview.src = e.target.result;
                preview.style.display = 'block';
            }
        };
        reader.readAsDataURL(input.files[0]);
    }
}

// Confirmation dialogs
function confirmDelete(message = 'Are you sure you want to delete this item?') {
    return confirm(message);
}

// Auto-hide alerts
setTimeout(function () {
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        if (alert.classList.contains('alert-success') || alert.classList.contains('alert-info')) {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }
    });
}, 5000);

// Search functionality
function initSearch() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('input', debounce(function (e) {
            const query = e.target.value.toLowerCase();
            const posts = document.querySelectorAll('.post-item');

            posts.forEach(post => {
                const title = post.querySelector('.post-title').textContent.toLowerCase();
                const content = post.querySelector('.post-excerpt').textContent.toLowerCase();

                if (title.includes(query) || content.includes(query)) {
                    post.style.display = 'block';
                } else {
                    post.style.display = 'none';
                }
            });
        }, 300));
    }
}

// Debounce function
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ============ POST INTERACTIONS (Reactions, Bookmarks, Copylink, Report, Block) ============

function reactPost(postId, reactionType) {
    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);
    formData.append('reaction_type', reactionType);

    fetch('/blog/post/' + postId + '/react', {
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                // Reload page to reflect reaction changes for now (simple approach)
                window.location.reload();
            } else {
                alert(data.error || 'Failed to add reaction');
            }
        })
        .catch(err => console.error(err));
}

function toggleBookmark(postId) {
    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);

    fetch('/blog/post/' + postId + '/bookmark', {
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                const textSpan = document.getElementById('bookmark-text-' + postId);
                if (textSpan) {
                    textSpan.textContent = data.bookmarked ? 'Unsave Post' : 'Save Post';
                }
                // Optionally toggle the icon class inside the dropdown
            }
        });
}

function copyPostLink(postId) {
    const url = window.location.origin + '/blog/post/' + postId;
    navigator.clipboard.writeText(url).then(() => {
        const toast = document.getElementById('copy-toast');
        if (toast) {
            toast.style.display = 'block';
            setTimeout(() => {
                toast.style.display = 'none';
            }, 3000);
        } else {
            alert('Link copied to clipboard!');
        }
    });
}

function showReportModal(type, targetId) {
    const modalEl = document.getElementById('reportModal');
    if (modalEl) {
        document.getElementById('report-type').value = type;
        document.getElementById('report-target-id').value = targetId;
        const modal = new bootstrap.Modal(modalEl);
        modal.show();
    }
}

function submitReport() {
    const type = document.getElementById('report-type').value;
    const targetId = document.getElementById('report-target-id').value;
    const reason = document.getElementById('report-reason').value;
    const description = document.getElementById('report-description').value;

    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);

    formData.append('report_type', type);
    formData.append('target_id', targetId);
    formData.append('reason', reason);
    formData.append('description', description);

    fetch('/auth/report', { // It's actually /blog/report based on the blueprint, let's fix the URL below
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                alert(data.message);
                const modalEl = document.getElementById('reportModal');
                const modal = bootstrap.Modal.getInstance(modalEl);
                if (modal) modal.hide();
            } else {
                alert(data.error);
            }
        });
}
// Fix URL for report endpoint since it was added to blog.py
document.addEventListener('DOMContentLoaded', function () {
    window.submitReport = function () {
        const type = document.getElementById('report-type').value;
        const targetId = document.getElementById('report-target-id').value;
        const reason = document.getElementById('report-reason').value;
        const description = document.getElementById('report-description').value;

        const formData = new FormData();
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
        if (csrfToken) formData.append('csrf_token', csrfToken);

        formData.append('report_type', type);
        formData.append('target_id', targetId);
        formData.append('reason', reason);
        formData.append('description', description);

        fetch('/blog/report', {
            method: 'POST',
            body: formData
        })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    alert(data.message);
                    const modalEl = document.getElementById('reportModal');
                    const modal = bootstrap.Modal.getInstance(modalEl);
                    if (modal) modal.hide();
                    document.getElementById('report-description').value = '';
                } else {
                    alert(data.error || 'Error submitting report');
                }
            });
    }
});

function blockUser(userId) {
    if (!confirm('Are you sure you want to block this user? They will no longer be able to interact with you.')) return;

    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);

    fetch('/auth/user/' + userId + '/block', {
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                alert('User blocked successfully.');
                window.location.reload();
            } else {
                alert(data.error || 'Failed to block user');
            }
        });
}

// Share / Repost a post
function sharePost(postId) {
    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);

    fetch('/blog/share/' + postId, {
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                const text = document.getElementById('share-text-' + postId);
                if (text) {
                    text.textContent = data.shared ? 'Shared' : 'Share';
                }
                const btn = document.getElementById('share-btn-' + postId);
                if (btn) {
                    if (data.shared) {
                        btn.classList.add('text-primary');
                    } else {
                        btn.classList.remove('text-primary');
                    }
                }
            }
        })
        .catch(err => console.error('Share error:', err));
}

// Like a post (simple like toggle)
function likePost(postId) {
    const formData = new FormData();
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
    if (csrfToken) formData.append('csrf_token', csrfToken);

    fetch('/blog/like/' + postId, {
        method: 'POST',
        body: formData
    })
        .then(r => r.json())
        .then(data => {
            if (data.success) {
                window.location.reload();
            }
        })
        .catch(err => console.error('Like error:', err));
}
