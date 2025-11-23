import os
import threading
import uuid
import pandas as pd
from shapely import wkt
from shapely.geometry import Point
import folium
from folium.plugins import MarkerCluster
from flask import Flask, render_template, request, jsonify, send_from_directory

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)

tasks = {}

def create_buffered_area(line, buffer_radius_meters):
    buffered_area = line.buffer(buffer_radius_meters / 111320)
    return buffered_area

def delete_files(*file_paths):
    for file_path in file_paths:
        try:
            os.remove(file_path)
        except OSError as e:
            print(f"Error deleting file {file_path}: {e}")

def plot_map(lines, buffer_radius_meters, houses, output_folder, map_file_name, csv_file_name):
    first_line_geometry = lines[0][0]
    midpoint = first_line_geometry.centroid
    folium_map = folium.Map(location=[midpoint.y, midpoint.x], zoom_start=13)

    houses_in_buffer = []
    expanded_buffer_radius = 3 * buffer_radius_meters
    precomputed_buffers = []
    precomputed_expanded_buffers = []
    marker_cluster = MarkerCluster().add_to(folium_map)

    for line, name, description in lines:
        buffered_area = create_buffered_area(line, buffer_radius_meters)
        expanded_buffered_area = create_buffered_area(line, expanded_buffer_radius)
        precomputed_buffers.append(buffered_area)
        precomputed_expanded_buffers.append(expanded_buffered_area)

        folium.PolyLine(
            locations=[(p[1], p[0]) for p in line.coords],
            color="red",
            weight=2.5,
            opacity=1,
            tooltip=f"{name}: {description}"
        ).add_to(folium_map)

        buffered_area_coords = [(coord[1], coord[0]) for coord in buffered_area.exterior.coords]
        folium.Polygon(
            locations=buffered_area_coords,
            fill_color='black',
            fill=True,
            fill_opacity=0.5
        ).add_to(folium_map)

    for _, row in houses.iterrows():
        house_point = Point(row['Długość geograficzna'], row['Szerokość geograficzna'])
        found_in_buffer = False
        found_in_expanded_buffer = False

        for buffered_area, expanded_buffered_area in zip(precomputed_buffers, precomputed_expanded_buffers):
            if buffered_area.contains(house_point):
                found_in_buffer = True
                houses_in_buffer.append({
                    'Gmina': row['Gmina'],
                    'Miejscowość': row['Miejscowość'],
                    'Ulica': row['Ulica'],
                    'Nr budynku': row['Nr budynku'],
                    'Szerokość geograficzna': row['Szerokość geograficzna'],
                    'Długość geograficzna': row['Długość geograficzna']
                })
                break
            elif expanded_buffered_area.contains(house_point):
                found_in_expanded_buffer = True

        color = 'green' if found_in_buffer else 'red' if found_in_expanded_buffer else None
        if color:
            folium.Marker(
                location=[row['Szerokość geograficzna'], row['Długość geograficzna']],
                icon=folium.Icon(color=color, icon='home'),
                tooltip=(
                    f"Home ({row['Szerokość geograficzna']}, {row['Długość geograficzna']})"
                    f" - {'In buffer' if found_in_buffer else 'In expanded buffer'}"
                )
            ).add_to(marker_cluster)

    houses_in_buffer_df = pd.DataFrame(houses_in_buffer)
    output_file_path = os.path.join(output_folder, csv_file_name)
    houses_in_buffer_df.to_csv(output_file_path, index=False)

    map_file_path = os.path.join(output_folder, map_file_name)
    folium_map.save(map_file_path)

    return folium_map, output_file_path

def background_task(task_id, lines_file_path, houses_file_path, buffer_radius_meters, map_file_name, csv_file_name):
    try:
        tasks[task_id] = {'status': 'processing', 'result': None, 'progress': 0, 'cancelled': False}

        df_lines = pd.read_csv(lines_file_path)
        df_houses = pd.read_csv(houses_file_path)

        total_steps = len(df_lines) + len(df_houses)
        current_step = 0

        df_lines['geometry'] = df_lines['WKT'].apply(wkt.loads)
        lines = list(zip(df_lines['geometry'], df_lines['nazwa'], df_lines['opis']))

        first_line_geometry = lines[0][0]
        midpoint = first_line_geometry.centroid
        folium_map = folium.Map(location=[midpoint.y, midpoint.x], zoom_start=13)
        marker_cluster = MarkerCluster().add_to(folium_map)

        precomputed_buffers = []
        precomputed_expanded_buffers = []
        expanded_buffer_radius = 3 * buffer_radius_meters

        for line, name, description in lines:
            if tasks[task_id]['cancelled']:
                tasks[task_id]['status'] = 'cancelled'
                return

            buffered_area = create_buffered_area(line, buffer_radius_meters)
            expanded_buffered_area = create_buffered_area(line, expanded_buffer_radius)
            precomputed_buffers.append(buffered_area)
            precomputed_expanded_buffers.append(expanded_buffered_area)

            folium.PolyLine(
                locations=[(p[1], p[0]) for p in line.coords],
                color="red",
                weight=2.5,
                opacity=1,
                tooltip=f"{name}: {description}"
            ).add_to(folium_map)

            buffered_area_coords = [(coord[1], coord[0]) for coord in buffered_area.exterior.coords]
            folium.Polygon(
                locations=buffered_area_coords,
                fill_color='black',
                fill=True,
                fill_opacity=0.5
            ).add_to(folium_map)

            current_step += 1
            tasks[task_id]['progress'] = int((current_step / total_steps) * 100)

        houses_in_buffer = []
        batch_size = 100
        num_batches = (len(df_houses) + batch_size - 1) // batch_size

        for batch_idx in range(num_batches):
            start_idx = batch_idx * batch_size
            end_idx = min((batch_idx + 1) * batch_size, len(df_houses))

            for _, row in df_houses.iloc[start_idx:end_idx].iterrows():
                if tasks[task_id]['cancelled']:
                    tasks[task_id]['status'] = 'cancelled'
                    return

                house_point = Point(row['Długość geograficzna'], row['Szerokość geograficzna'])
                found_in_buffer = False
                found_in_expanded_buffer = False

                for buffered_area, expanded_buffered_area in zip(precomputed_buffers, precomputed_expanded_buffers):
                    if buffered_area.contains(house_point):
                        found_in_buffer = True
                        houses_in_buffer.append({
                            'Gmina': row['Gmina'],
                            'Miejscowość': row['Miejscowość'],
                            'Ulica': row['Ulica'],
                            'Nr budynku': row['Nr budynku'],
                            'Szerokość geograficzna': row['Szerokość geograficzna'],
                            'Długość geograficzna': row['Długość geograficzna']
                        })
                        break
                    elif expanded_buffered_area.contains(house_point):
                        found_in_expanded_buffer = True

                if found_in_buffer:
                    color = 'green'
                elif found_in_expanded_buffer:
                    color = 'red'
                else:
                    continue

                folium.Marker(
                    location=[row['Szerokość geograficzna'], row['Długość geograficzna']],
                    icon=folium.Icon(color=color, icon='home'),
                    tooltip=(
                        f"Home ({row['Szerokość geograficzna']}, {row['Długość geograficzna']})"
                        f" - {'In buffer' if found_in_buffer else 'In expanded buffer'}"
                    )
                ).add_to(marker_cluster)

            current_step += (end_idx - start_idx)
            tasks[task_id]['progress'] = int((current_step / total_steps) * 100)

        houses_in_buffer_df = pd.DataFrame(houses_in_buffer)
        output_file_path = os.path.join(app.config['PROCESSED_FOLDER'], csv_file_name)
        houses_in_buffer_df.to_csv(output_file_path, index=False)

        map_file_path = os.path.join(app.config['PROCESSED_FOLDER'], map_file_name)
        folium_map.save(map_file_path)

        tasks[task_id]['status'] = 'completed'
        tasks[task_id]['result'] = {'csv': output_file_path, 'map': map_file_path}

    except Exception as e:
        tasks[task_id]['status'] = 'failed'
        tasks[task_id]['result'] = str(e)

    delete_files(lines_file_path, houses_file_path)

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload():
    lines_file = request.files.get('lines_file')
    houses_file = request.files.get('houses_file')
    csv_file_name = request.form.get('csv_file_name', 'wyniki.csv') + '.csv'
    map_file_name = request.form.get('map_file_name', 'mapa') + '.html'
    buffer_radius_meters = int(request.form.get('radius', 30))

    if not lines_file or not houses_file:
        return jsonify({'status': 'error', 'message': 'No file selected'}), 400

    lines_file_path = os.path.join(app.config['UPLOAD_FOLDER'], lines_file.filename)
    houses_file_path = os.path.join(app.config['UPLOAD_FOLDER'], houses_file.filename)

    lines_file.save(lines_file_path)
    houses_file.save(houses_file_path)

    task_id = str(uuid.uuid4())
    tasks[task_id] = {'status': 'processing', 'result': None}

    thread = threading.Thread(target=background_task,
                              args=(task_id, lines_file_path, houses_file_path, buffer_radius_meters, map_file_name, csv_file_name))
    thread.start()

    return jsonify({'status': 'started', 'task_id': task_id})

@app.route('/status/<task_id>', methods=['GET'])
def status(task_id):
    task = tasks.get(task_id)
    if task:
        return jsonify(task)
    else:
        return jsonify({'status': 'error', 'message': 'Task not found'}), 404

@app.route('/stop/<task_id>', methods=['POST'])
def stop_task(task_id):
    task = tasks.get(task_id)
    if task:
        task['cancelled'] = True
        return jsonify({'status': 'cancelling'})
    else:
        return jsonify({'status': 'error', 'message': 'Task not found'}), 404

@app.route('/files/processed/<nazwa>')
def download_file(nazwa):
    return send_from_directory(app.config['PROCESSED_FOLDER'], nazwa)

if __name__ == "__main__":
    app.run(debug=True)