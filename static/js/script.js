
document.addEventListener("DOMContentLoaded", function () {

    // Get the chart element from the dashboard
    const chartElement = document.getElementById("activityChart");

    // Display the chart only when the dashboard contains it
    if (chartElement) {

        // Get monthly transaction data from Flask
        let chartData = [];

        try {
            chartData = JSON.parse(chartElement.dataset.chart || "[]");
        } catch (error) {
            console.error("Unable to read chart data:", error);
        }

        // Prepare chart labels and values
        const labels = chartData.map(item => item.month);
        const incomeData = chartData.map(item => Number(item.income));
        const expenseData = chartData.map(item => Number(item.expenses));

        // Create the monthly income and expense chart
        new Chart(chartElement, {
            type: "bar",

            data: {
                labels: labels,

                datasets: [
                    {
                        label: "Income",
                        data: incomeData,
                        backgroundColor: "#9b89c7",
                        borderRadius: 6,
                        barThickness: 18
                    },
                    {
                        label: "Expenses",
                        data: expenseData,
                        backgroundColor: "#d9d3e7",
                        borderRadius: 6,
                        barThickness: 18
                    }
                ]
            },

            options: {
                responsive: true,
                maintainAspectRatio: true,

                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            usePointStyle: true,
                            padding: 20,
                            font: {
                                family: "DM Sans",
                                size: 12
                            }
                        }
                    }
                },

                scales: {
                    x: {
                        grid: {
                            display: false
                        },
                        ticks: {
                            font: {
                                family: "DM Sans"
                            }
                        }
                    },

                    y: {
                        beginAtZero: true,
                        grid: {
                            color: "#f0eff3"
                        },
                        ticks: {
                            font: {
                                family: "DM Sans"
                            }
                        }
                    }
                }
            }
        });
    }

});
