/**
 * MediStock Frontend Scripts
 * Handles theme switching (Light/Dark), sidebar toggling, live navbar clock,
 * Chart.js graphs with dynamic theme adaptation, and interactive modals.
 */

(function () {
    const THEME_STORAGE_KEY = 'medistock_theme';
    let categoryChartInstance = null;
    let expiryChartInstance = null;

    function getSavedTheme() {
        try {
            const saved = localStorage.getItem(THEME_STORAGE_KEY);
            return saved === 'dark' ? 'dark' : 'light';
        } catch (e) {
            return 'light';
        }
    }

    function saveTheme(theme) {
        try {
            localStorage.setItem(THEME_STORAGE_KEY, theme);
        } catch (e) {
            // Ignore storage errors in restricted environments
        }
    }

    function getChartPalette(theme) {
        if (theme === 'dark') {
            return {
                textColor: '#94A3B8',
                gridColor: '#334155',
                barColor: '#38BDF8',
                barHoverColor: '#7DD3FC',
                doughnutBorder: '#1E293B',
                doughnutColors: [
                    '#EF4444', // Expired
                    '#FB923C', // Within 7 Days
                    '#F59E0B', // Within 30 Days
                    '#38BDF8', // Within 60 Days
                    '#22C55E'  // Safe
                ],
                tooltipBg: '#0F172A',
                tooltipTitle: '#F8FAFC',
                tooltipBody: '#E2E8F0',
                tooltipBorder: '#334155'
            };
        }
        return {
            textColor: '#64748B',
            gridColor: '#f1f5f9',
            barColor: '#10b981',
            barHoverColor: '#059669',
            doughnutBorder: '#ffffff',
            doughnutColors: [
                '#ef4444',
                '#f97316',
                '#f59e0b',
                '#3b82f6',
                '#10b981'
            ],
            tooltipBg: '#1e293b',
            tooltipTitle: '#ffffff',
            tooltipBody: '#e2e8f0',
            tooltipBorder: '#334155'
        };
    }

    function updateChartsTheme(theme) {
        const palette = getChartPalette(theme);

        if (categoryChartInstance) {
            categoryChartInstance.data.datasets[0].backgroundColor = palette.barColor;
            categoryChartInstance.data.datasets[0].hoverBackgroundColor = palette.barHoverColor;
            categoryChartInstance.options.scales.y.grid.color = palette.gridColor;
            categoryChartInstance.options.scales.y.ticks.color = palette.textColor;
            categoryChartInstance.options.scales.x.ticks.color = palette.textColor;
            categoryChartInstance.options.plugins.tooltip.backgroundColor = palette.tooltipBg;
            categoryChartInstance.options.plugins.tooltip.titleColor = palette.tooltipTitle;
            categoryChartInstance.options.plugins.tooltip.bodyColor = palette.tooltipBody;
            categoryChartInstance.options.plugins.tooltip.borderColor = palette.tooltipBorder;
            categoryChartInstance.update();
        }

        if (expiryChartInstance) {
            expiryChartInstance.data.datasets[0].backgroundColor = palette.doughnutColors;
            expiryChartInstance.data.datasets[0].borderColor = palette.doughnutBorder;
            expiryChartInstance.options.plugins.legend.labels.color = palette.textColor;
            expiryChartInstance.options.plugins.tooltip.backgroundColor = palette.tooltipBg;
            expiryChartInstance.options.plugins.tooltip.titleColor = palette.tooltipTitle;
            expiryChartInstance.options.plugins.tooltip.bodyColor = palette.tooltipBody;
            expiryChartInstance.options.plugins.tooltip.borderColor = palette.tooltipBorder;
            expiryChartInstance.update();
        }
    }

    function updateToggleButtons(theme) {
        const buttons = document.querySelectorAll('[data-theme-toggle]');
        const isDark = theme === 'dark';
        buttons.forEach(function (btn) {
            btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
            btn.setAttribute('title', isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode');
            btn.setAttribute('aria-label', isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode');
            const labelEl = btn.querySelector('.theme-label');
            if (labelEl) {
                labelEl.textContent = isDark ? 'Light' : 'Dark';
            }
        });
    }

    function applyTheme(theme, persist = true) {
        const normalized = theme === 'dark' ? 'dark' : 'light';
        document.documentElement.setAttribute('data-theme', normalized);
        document.documentElement.setAttribute('data-bs-theme', normalized);
        if (persist) {
            saveTheme(normalized);
        }
        updateToggleButtons(normalized);
        updateChartsTheme(normalized);
    }

    // Expose globally in case any inline script needs current theme
    window.MediStockTheme = {
        get: getSavedTheme,
        apply: applyTheme
    };

    document.addEventListener('DOMContentLoaded', function () {
        // 0. Initialize & Bind Theme Toggle
        const initialTheme = getSavedTheme();
        applyTheme(initialTheme, false);

        document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const current = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
                const next = current === 'dark' ? 'light' : 'dark';
                applyTheme(next, true);
            });
        });

        // 1. Sidebar Toggle
        const sidebarToggleBtn = document.getElementById('sidebarToggle');
        const sidebar = document.getElementById('sidebar');
        const mainContent = document.getElementById('main-content');

        if (sidebarToggleBtn && sidebar) {
            sidebarToggleBtn.addEventListener('click', function (e) {
                e.preventDefault();
                if (window.innerWidth < 992) {
                    sidebar.classList.toggle('show');
                } else {
                    sidebar.classList.toggle('collapsed');
                    if (mainContent) {
                        mainContent.classList.toggle('expanded');
                    }
                }
            });
        }

        // 2. Real-time Live Clock in Top Navbar
        function updateClock() {
            const clockEl = document.getElementById('liveClock');
            if (clockEl) {
                const now = new Date();
                const options = {
                    weekday: 'short',
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                    second: '2-digit'
                };
                clockEl.textContent = now.toLocaleDateString('en-IN', options);
            }
        }
        updateClock();
        setInterval(updateClock, 1000);

        // 3. Auto-dismiss Bootstrap Alerts after 6 seconds
        const alerts = document.querySelectorAll('.alert-dismissible');
        alerts.forEach(function (alert) {
            setTimeout(function () {
                try {
                    const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
                    bsAlert.close();
                } catch (e) {
                    // Ignore if already dismissed
                }
            }, 6000);
        });

        // 4. Load Dashboard Chart.js Graphs (if on dashboard page)
        const categoryChartCanvas = document.getElementById('categoryStockChart');
        const expiryChartCanvas = document.getElementById('expiryBreakdownChart');

        if (categoryChartCanvas && expiryChartCanvas && typeof Chart !== 'undefined') {
            fetch('/api/dashboard/chart-data')
                .then(response => response.json())
                .then(data => {
                    const activeTheme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
                    const palette = getChartPalette(activeTheme);

                    // Stock by Category Bar Chart
                    categoryChartInstance = new Chart(categoryChartCanvas, {
                        type: 'bar',
                        data: {
                            labels: data.categories.labels,
                            datasets: [{
                                label: 'Available Units',
                                data: data.categories.data,
                                backgroundColor: palette.barColor,
                                hoverBackgroundColor: palette.barHoverColor,
                                borderRadius: 6
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {
                                legend: { display: false },
                                tooltip: {
                                    backgroundColor: palette.tooltipBg,
                                    titleColor: palette.tooltipTitle,
                                    bodyColor: palette.tooltipBody,
                                    borderColor: palette.tooltipBorder,
                                    borderWidth: 1
                                }
                            },
                            scales: {
                                y: {
                                    beginAtZero: true,
                                    grid: { color: palette.gridColor },
                                    ticks: { color: palette.textColor }
                                },
                                x: {
                                    grid: { display: false },
                                    ticks: { color: palette.textColor }
                                }
                            }
                        }
                    });

                    // Expiry Breakdown Doughnut Chart
                    expiryChartInstance = new Chart(expiryChartCanvas, {
                        type: 'doughnut',
                        data: {
                            labels: data.expiry.labels,
                            datasets: [{
                                data: data.expiry.data,
                                backgroundColor: palette.doughnutColors,
                                borderWidth: 2,
                                borderColor: palette.doughnutBorder
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {
                                legend: {
                                    position: 'bottom',
                                    labels: {
                                        color: palette.textColor,
                                        boxWidth: 12,
                                        padding: 10,
                                        font: { size: 11 }
                                    }
                                },
                                tooltip: {
                                    backgroundColor: palette.tooltipBg,
                                    titleColor: palette.tooltipTitle,
                                    bodyColor: palette.tooltipBody,
                                    borderColor: palette.tooltipBorder,
                                    borderWidth: 1
                                }
                            },
                            cutout: '65%'
                        }
                    });
                })
                .catch(err => console.error('Error fetching dashboard chart data:', err));
        }

        // 5. Dynamic Setup for FEFO Dispatch Modal
        const dispatchModal = document.getElementById('dispatchModal');
        if (dispatchModal) {
            dispatchModal.addEventListener('show.bs.modal', function (event) {
                const button = event.relatedTarget;
                if (button) {
                    const medId = button.getAttribute('data-med-id');
                    const medName = button.getAttribute('data-med-name');
                    const medStock = button.getAttribute('data-med-stock');

                    const selectEl = dispatchModal.querySelector('#dispatchMedicineSelect');
                    const infoEl = dispatchModal.querySelector('#dispatchMedInfo');

                    if (selectEl && medId) {
                        selectEl.value = medId;
                    }
                    if (infoEl && medName) {
                        infoEl.textContent = `Medicine: ${medName} (Available non-expired units: ${medStock || '0'})`;
                    }
                }
            });
        }

        // 6. Dynamic Setup for Batch Adjust Modal
        const adjustModal = document.getElementById('adjustModal');
        if (adjustModal) {
            adjustModal.addEventListener('show.bs.modal', function (event) {
                const button = event.relatedTarget;
                if (button) {
                    const batchId = button.getAttribute('data-batch-id');
                    const batchNum = button.getAttribute('data-batch-number');
                    const currentQty = button.getAttribute('data-current-qty');

                    const batchIdInput = adjustModal.querySelector('#adjustBatchId');
                    const batchLabel = adjustModal.querySelector('#adjustBatchLabel');
                    const qtyInput = adjustModal.querySelector('#adjustNewQuantity');

                    if (batchIdInput) batchIdInput.value = batchId;
                    if (batchLabel) batchLabel.textContent = `Batch #${batchNum} (Current Stock: ${currentQty})`;
                    if (qtyInput) qtyInput.value = currentQty;
                }
            });
        }
    });
})();
