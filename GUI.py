from flask import Flask, jsonify, render_template_string
import firebase_admin
from firebase_admin import credentials, db
import datetime

app = Flask(__name__)

cred = credentials.Certificate("electronic-systems-in-action-firebase-adminsdk-fbsvc-3417217150.json")
firebase_admin.initialize_app(cred, {
    'databaseURL': 'https://electronic-systems-in-action-default-rtdb.firebaseio.com/'
})

def predict_days_remaining(remaining_cable, initial_cable=1000.0, total_days=10.0):
    consumption_rate = initial_cable / total_days
    days_remaining = remaining_cable / consumption_rate
    return days_remaining

def get_marker_data():
    drums_ref = db.reference('drums')
    data = drums_ref.get()
    markers = []
    if data:
        for drum_id, drum in data.items():
            wire_history = drum.get("wire_history", {})
            sorted_history = dict(sorted(wire_history.items()))
            formatted_wire_history = {
                datetime.datetime.fromtimestamp(int(ts)).strftime('%I:%M %p'): value
                for ts, value in sorted_history.items()
            }

            wire_remaining = drum.get("wire_remaining", 1000.0)
            predicted_days = predict_days_remaining(wire_remaining)

            marker = {
                "id": drum_id,
                "lat": drum.get("lat"),
                "lng": drum.get("lng"),
                "alt": drum.get("alt", "N/A"),
                "wire_history": formatted_wire_history,
                "temperature": drum.get("temperature", "N/A"),
                "predicted_days": predicted_days
            }
            markers.append(marker)
    return markers

@app.route("/get_markers")
def get_markers():
    return jsonify(get_marker_data())

@app.route("/")
def index():
    html = '''
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="utf-8">
        <title>Dynamic Firebase Map with History Graph</title>
        <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css" />
        <style>
          body {
            border: 5px solid blue;
            margin: 10px;
          }
          #map {
            width: 100%;
            height: 80vh;
          }
          .chart-container {
            width: 400px;
            height: 250px;
            margin-top: 10px;
          }
          .info-table {
            border: 2px solid blue;
            background-color: #d0e7ff;
            border-collapse: collapse;
            width: 100%;
            margin-top: 5px;
            font-family: Arial, sans-serif;
            font-size: 14px;
          }
          .info-table th, .info-table td {
            border: 1px solid blue;
            padding: 8px;
          }
        </style>
      </head>
      <body>
        <div id="map"></div>
        <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <script>
          var map = L.map('map').setView([29.94553, 31.71337], 12);
          L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(map);

          var markersLayer = L.layerGroup().addTo(map);

          function updateMarkers() {
            fetch('/get_markers')
              .then(response => response.json())
              .then(data => {
                markersLayer.clearLayers();
                data.forEach(marker => {
                  if (marker.lat && marker.lng) {
                    var tempValue = Number(marker.temperature);
                    var tempStatus = "";
                    if (!isNaN(tempValue)) {
                      tempStatus = tempValue < 40 
                        ? "[Safety mode]" 
                        : "<b style='color:red;'>Warning ⚠️</b>";
                    }

                    var popupContent = `
                      <table class="info-table">
                        <tr>
                          <th>Drum ID</th>
                          <td>${marker.id}</td>
                        </tr>
                        <tr>
                          <th>Altitude</th>
                          <td>${marker.alt} m</td>
                        </tr>
                        <tr>
                          <th>Temperature</th>
                          <td>${marker.temperature} °C ${tempStatus}</td>
                        </tr>
                      </table>
                      <div class="chart-container">
                        <canvas id="chart-${marker.id}"></canvas>
                      </div>
                      <div id="prediction-${marker.id}" style="margin-top: 10px; font-family: Arial, sans-serif;"></div>
                    `;

                    var leafletMarker = L.marker([marker.lat, marker.lng]).bindPopup(popupContent).addTo(markersLayer);

                    leafletMarker.on('popupopen', function() {
                      var ctx = document.getElementById('chart-' + marker.id).getContext('2d');
                      var labels = Object.keys(marker.wire_history);
                      var dataPoints = labels.map(function(label) {
                        return Number(marker.wire_history[label]);
                      });

                      new Chart(ctx, {
                        type: 'line',
                        data: {
                          labels: labels,
                          datasets: [{
                            label: 'Cable Length (m)',
                            data: dataPoints,
                            fill: true,
                            tension: 0.4,
                            pointRadius: 4,
                            backgroundColor: 'rgba(54, 162, 235, 0.2)',
                            borderColor: 'rgba(54, 162, 235, 1)',
                            borderWidth: 2,
                            pointBackgroundColor: 'rgba(54, 162, 235, 1)'
                          }]
                        },
                        options: {
                          scales: {
                            x: {
                              title: {
                                display: true,
                                text: 'Time'
                              }
                            },
                            y: {
                              beginAtZero: true,
                              title: {
                                display: true,
                                text: 'Cable Length (m)'
                              }
                            }
                          },
                          plugins: {
                            legend: {
                              display: true
                            }
                          }
                        }
                      });

                      if (marker.predicted_days !== null) {
                        document.getElementById('prediction-' + marker.id).innerHTML =
                          'The predicted remaining days is: ' + marker.predicted_days.toFixed(1);
                      }
                    });
                  }
                });
              })
              .catch(console.error);
          }

          setInterval(updateMarkers, 10000);
          updateMarkers();
        </script>
      </body>
    </html>
    '''
    return render_template_string(html)

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
