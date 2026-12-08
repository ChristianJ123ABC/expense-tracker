//Sources

//chart.js graphs
//https://www.chartjs.org/docs/latest/charts/doughnut.html#pie
//https://www.chartjs.org/docs/latest/charts/bar.html
//https://www.chartjs.org/docs/latest/configuration/subtitle.html
//https://www.chartjs.org/docs/latest/configuration/tooltip.html#label-callback
//https://www.chartjs.org/docs/latest/axes/cartesian/linear.html



//Colours used in the same order every time so each category keeps its colour
var colours = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];

//Parses the data from /dashboard and displays it

var categoryCanvas = document.getElementById("categoryChart");
if (categoryCanvas) {
    new Chart(categoryCanvas, {
        type: "doughnut",
        data: {
            labels: JSON.parse(categoryCanvas.dataset.names),
            datasets: [{
                data: JSON.parse(categoryCanvas.dataset.totals),
                backgroundColor: colours,
                borderColor: "#efe5e5", //same as the page background so the slices look split up
                borderWidth: 2
            }]
        },
        options:{
            maintainAspectRatio: false,
            plugins:{
                legend: { position: "bottom" },
                title: { display: true, text: "Spending by Category"},
                subtitle: {display: true, text: "Current Month"},
                //Shows "Rent: 900.00 EUR" when hovering instead of just the number
                tooltip: {
                    callbacks: {
                        label: function(item) {
                            return item.label + ": " + item.parsed.toFixed(2) + " EUR";
                        }
                    }
                }
            }
        }
    });
}

var monthCanvas = document.getElementById("monthChart");
if (monthCanvas) {
    var currency = JSON.parse(monthCanvas.dataset.currency);

    new Chart(monthCanvas, {
        type: "bar",
        data: {
            labels: JSON.parse(monthCanvas.dataset.labels),
            datasets: [
                { label: "Income", data: JSON.parse(monthCanvas.dataset.income), backgroundColor: colours[0], borderRadius: 4 },
                { label: "Expenses", data: JSON.parse(monthCanvas.dataset.expenses), backgroundColor: colours[1], borderRadius: 4 }
            ]
        },
        options:{
            maintainAspectRatio: false,
            scales: {
                x: { grid: { display: false } }, //no vertical lines
                y: { beginAtZero: true, title: { display: true, text: currency } }
            },
            plugins:{
                legend: { position: "bottom" },
                title: { display: true, text: "Income vs Expenses"},
                subtitle: { display: true, text: "Last 6 Months"},
                tooltip: {
                    callbacks: {
                        label: function(item) {
                            return item.dataset.label + ": " + item.parsed.y.toFixed(2) + " " + currency;
                        }
                    }
                }
            }
        }
    });
}