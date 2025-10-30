import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from collections import defaultdict, deque
import os

print("=== Major Prerequisite Analyzer ===")

# Step 1: Load the data with encoding handling
print("Loading data files...")
try:
    # Try different encodings for the CSV file
    encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
    
    for encoding in encodings:
        try:
            registrars_df = pd.read_csv('20250919_Registrars_Data(in).csv', encoding=encoding)
            print(f"✓ CSV loaded successfully with {encoding} encoding!")
            break
        except UnicodeDecodeError:
            continue
    else:
        # If all encodings fail, try with error handling
        print("Trying with error handling...")
        registrars_df = pd.read_csv('20250919_Registrars_Data(in).csv', encoding='utf-8', errors='replace')
    
    # Load the Excel file
    cns_df = pd.read_excel('CNS_Majors_Data.xlsx')
    print("✓ Excel file loaded successfully!")
    
except FileNotFoundError as e:
    print(f"Error: {e}")
    print("Please make sure both data files are in the same directory as this script")
    print("Current directory files:", os.listdir('.'))
    exit()

# Step 2: Clean and standardize course codes
def extract_course_code(course_str):
    """Extract standardized course code like 'ACC201' from various formats"""
    if pd.isna(course_str):
        return None
    # Handle formats like "ACC 201", "MTH 103", "CSE 102"
    course_str = str(course_str).strip()
    parts = course_str.split()
    if len(parts) >= 2:
        # Check if second part is a number (course code)
        if parts[1].isdigit():
            return f"{parts[0]}{parts[1]}"
    # If no space, try to split by character types
    if any(char.isdigit() for char in course_str):
        for i, char in enumerate(course_str):
            if char.isdigit():
                subject = course_str[:i]
                code = course_str[i:]
                return f"{subject}{code}"
    return course_str.replace(" ", "")

# Apply to both datasets
print("Processing course codes...")
cns_df['course_code'] = cns_df['Course'].apply(extract_course_code)
registrars_df['course_code'] = registrars_df['SUBJECT'] + registrars_df['CRSE_CODE'].astype(str)

# Display sample data to verify
print("\nSample from CNS data:")
print(cns_df[['Course', 'course_code']].head())
print("\nSample from Registrars data:")
print(registrars_df[['SUBJECT', 'CRSE_CODE', 'course_code']].head())

# Step 3: Build Prerequisite Dictionary
def build_prereq_dict(registrars_df):
    """Build a dictionary of course -> prerequisites"""
    prereq_dict = {}
    
    # Group by course
    for course_code, group in registrars_df.groupby('course_code'):
        prerequisites = set()
        
        # Look for prerequisite entries (REQUISITE_TYPE = 'PRE')
        prereq_rows = group[group['REQUISITE_TYPE'] == 'PRE']
        
        for _, row in prereq_rows.iterrows():
            if pd.notna(row['RQDET_CRSE']):
                prereq_course = extract_course_code(row['RQDET_CRSE'])
                if prereq_course and prereq_course != course_code:
                    prerequisites.add(prereq_course)
        
        # Also check for any course mentions in RQDET_CRSE
        for _, row in group.iterrows():
            if pd.notna(row['RQDET_CRSE']):
                prereq_course = extract_course_code(row['RQDET_CRSE'])
                if prereq_course and prereq_course != course_code:
                    prerequisites.add(prereq_course)
        
        prereq_dict[course_code] = list(prerequisites)
    
    return prereq_dict

print("Building prerequisite dictionary...")
prereq_dict = build_prereq_dict(registrars_df)
print(f"✓ Found {len(prereq_dict)} courses with prerequisites")

# Show some examples
print("\nSample prerequisites found:")
for i, (course, prereqs) in enumerate(prereq_dict.items()):
    if prereqs:
        print(f"  {course}: {prereqs}")
    if i >= 5:  # Show first 5 examples
        break

# Step 4: Extract Major Requirements
def get_major_courses(major_name, cns_df):
    """Get all courses required for a specific major with their year placement"""
    major_courses = {}
    
    major_data = cns_df[cns_df['Major Title'] == major_name]
    
    for _, row in major_data.iterrows():
        course_code = row['course_code']
        if course_code and pd.notna(course_code):
            year = row['Year']
            if course_code not in major_courses:
                major_courses[course_code] = []
            major_courses[course_code].append(year)
    
    return major_courses

def get_all_prereqs(course_code, prereq_dict, visited=None):
    """Get all prerequisites (direct and indirect) for a course"""
    if visited is None:
        visited = set()
    
    if course_code in visited or course_code not in prereq_dict:
        return set()
    
    visited.add(course_code)
    all_prereqs = set(prereq_dict[course_code])
    
    for prereq in prereq_dict[course_code]:
        all_prereqs.update(get_all_prereqs(prereq, prereq_dict, visited))
    
    return all_prereqs

def get_prereq_chain_length(course_code, prereq_dict, visited=None):
    """Calculate the length of the longest prerequisite chain"""
    if visited is None:
        visited = set()
    
    if course_code in visited or course_code not in prereq_dict or not prereq_dict[course_code]:
        return 0
    
    visited.add(course_code)
    max_length = 0
    
    for prereq in prereq_dict[course_code]:
        length = 1 + get_prereq_chain_length(prereq, prereq_dict, visited)
        max_length = max(max_length, length)
    
    return max_length

# Step 5: Identify Bottlenecks
def analyze_bottlenecks(major_courses, prereq_dict):
    """Identify potential bottlenecks in the major requirements"""
    
    # 1. Count prerequisite usage across all major courses
    prereq_usage = defaultdict(list)
    
    for course_code in major_courses.keys():
        # Get all prerequisites (direct and indirect)
        all_prereqs = get_all_prereqs(course_code, prereq_dict)
        for prereq in all_prereqs:
            prereq_usage[prereq].append(course_code)
    
    # 2. Identify courses that are prerequisites for multiple major courses
    multi_usage_prereqs = {prereq: courses for prereq, courses in prereq_usage.items() 
                          if len(courses) > 1}
    
    # 3. Identify long prerequisite chains
    long_chains = {}
    for course_code in major_courses.keys():
        chain_length = get_prereq_chain_length(course_code, prereq_dict)
        if chain_length >= 2:  # Chains of 2 or more courses
            long_chains[course_code] = chain_length
    
    # 4. Complex prerequisites (multiple conditions)
    complex_prereqs = {}
    for course_code in major_courses.keys():
        if course_code in prereq_dict:
            prereq_count = len(prereq_dict[course_code])
            if prereq_count > 1:
                complex_prereqs[course_code] = prereq_count
    
    return {
        'multi_usage_prereqs': multi_usage_prereqs,
        'long_chains': long_chains,
        'complex_prereqs': complex_prereqs,
        'prereq_usage': dict(prereq_usage)
    }

def generate_bottleneck_report(major_name, major_courses, bottlenecks):
    """Generate a comprehensive bottleneck report"""
    print(f"\n{'='*60}")
    print(f"BOTTLENECK ANALYSIS FOR: {major_name}")
    print(f"{'='*60}")
    
    print(f"\n📊 MAJOR OVERVIEW:")
    print(f"   Total required courses: {len(major_courses)}")
    
    print(f"\n🚨 HIGH-DEMAND PREREQUISITES (used by multiple courses):")
    if bottlenecks['multi_usage_prereqs']:
        for prereq, dependent_courses in bottlenecks['multi_usage_prereqs'].items():
            print(f"   🔗 {prereq} required by: {', '.join(dependent_courses)}")
    else:
        print("   No high-demand prerequisites found")
    
    print(f"\n⛓️ LONG PREREQUISITE CHAINS (potential delays):")
    if bottlenecks['long_chains']:
        for course, length in bottlenecks['long_chains'].items():
            print(f"   📏 {course}: {length}-course chain")
    else:
        print("   No long prerequisite chains found")
    
    print(f"\n🧩 COMPLEX PREREQUISITE SETS (multiple requirements):")
    if bottlenecks['complex_prereqs']:
        for course, count in bottlenecks['complex_prereqs'].items():
            print(f"   🎯 {course}: {count} prerequisites")
    else:
        print("   No complex prerequisite sets found")

# Step 6: Show available majors and run analysis
print("\nAvailable majors in the dataset:")
available_majors = cns_df['Major Title'].unique()
for i, major in enumerate(available_majors, 1):
    print(f"  {i}. {major}")

# Run analysis for the first major
if len(available_majors) > 0:
    target_major = available_majors[0]
    print(f"\nAnalyzing: {target_major}")
    
    major_courses = get_major_courses(target_major, cns_df)
    print(f"Found {len(major_courses)} courses for this major")
    
    if major_courses:
        bottlenecks = analyze_bottlenecks(major_courses, prereq_dict)
        generate_bottleneck_report(target_major, major_courses, bottlenecks)
        
        # Show detailed course information
        print(f"\n📚 COURSE DETAILS:")
        for course, years in major_courses.items():
            prereqs = prereq_dict.get(course, [])
            unique_years = list(set(years))
            print(f"   {course} (typically taken in: {', '.join(unique_years)})")
            if prereqs:
                print(f"      Prerequisites: {', '.join(prereqs)}")
            else:
                print(f"      No prerequisites found")
    else:
        print("No courses found for this major!")
else:
    print("No majors found in the dataset!")

print(f"\n✅ Analysis complete!")

import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from collections import defaultdict

# [Keep all the previous code up to the bottleneck analysis]

# Enhanced Visualization Function
def create_enhanced_network_graph(major_courses, prereq_dict, major_name):
    """Create a colored network graph showing bottlenecks"""
    G = nx.DiGraph()
    
    # Add nodes for all major courses and their prerequisites
    all_courses = set()
    for course_code in major_courses.keys():
        all_courses.add(course_code)
        all_courses.update(get_all_prereqs(course_code, prereq_dict))
    
    # Add edges and nodes with attributes
    node_colors = []
    node_sizes = []
    
    for course_code in all_courses:
        G.add_node(course_code)
        
        # Color coding
        if course_code in major_courses:
            # Major requirement courses
            node_colors.append('lightblue')
            node_sizes.append(2000)
        else:
            # Prerequisite-only courses
            node_colors.append('lightgreen')
            node_sizes.append(1500)
        
        # Add prerequisite edges
        if course_code in prereq_dict:
            for prereq in prereq_dict[course_code]:
                if prereq in all_courses:
                    G.add_edge(prereq, course_code)
    
    # Create the plot
    plt.figure(figsize=(15, 10))
    pos = nx.spring_layout(G, k=1, iterations=50)
    
    nx.draw_networkx_nodes(G, pos, node_color=node_colors, 
                          node_size=node_sizes, alpha=0.9)
    nx.draw_networkx_edges(G, pos, edge_color='gray', 
                          arrows=True, arrowsize=20, alpha=0.6)
    nx.draw_networkx_labels(G, pos, font_size=8, font_weight='bold')
    
    plt.title(f"Prerequisite Network for {major_name}\n"
              f"Blue: Major Requirements | Green: Prerequisites Only", 
              size=14)
    plt.axis('off')
    plt.tight_layout()
    plt.show()
    
    return G

# Year Placement Analysis
def analyze_year_placement_conflicts(major_courses, prereq_dict):
    """Identify courses that might have year placement issues with prerequisites"""
    conflicts = []
    
    year_order = {'Freshman': 1, 'Sophomore': 2, 'Junior': 3, 'Senior': 4}
    
    for course, years in major_courses.items():
        course_min_year = min([year_order.get(year, 5) for year in years])
        
        # Check prerequisites
        all_prereqs = get_all_prereqs(course, prereq_dict)
        for prereq in all_prereqs:
            if prereq in major_courses:
                prereq_years = major_courses[prereq]
                prereq_max_year = max([year_order.get(year, 0) for year in prereq_years])
                
                # Conflict if prerequisite is scheduled same year or later
                if prereq_max_year >= course_min_year:
                    conflicts.append({
                        'course': course,
                        'prereq': prereq,
                        'course_year': min(years),
                        'prereq_year': max(prereq_years),
                        'issue': f"{course} ({min(years)}) requires {prereq} ({max(prereq_years)})"
                    })
    
    return conflicts

# 4-Year Plan Generator
def generate_4_year_plan(major_courses, prereq_dict, bottlenecks):
    """Generate an optimal 4-year course sequence"""
    year_order = {'Freshman': 1, 'Sophomore': 2, 'Junior': 3, 'Senior': 4}
    
    # Group courses by typical year
    year_plans = {
        'Freshman': [],
        'Sophomore': [], 
        'Junior': [],
        'Senior': []
    }
    
    for course, years in major_courses.items():
        # Place in earliest typical year
        earliest_year = min(years, key=lambda x: year_order.get(x, 5))
        year_plans[earliest_year].append(course)
    
    # Identify critical path courses
    critical_courses = set()
    for prereq, dependent_courses in bottlenecks['multi_usage_prereqs'].items():
        if len(dependent_courses) >= 3:  # High-usage prerequisites
            critical_courses.add(prereq)
    
    for course in bottlenecks['long_chains']:
        if bottlenecks['long_chains'][course] >= 3:  # Long chains
            critical_courses.add(course)
    
    print(f"\n🎯 CRITICAL PATH COURSES (Prioritize These):")
    for course in sorted(critical_courses):
        if course in major_courses:
            print(f"   ⭐ {course} - {', '.join(major_courses[course])}")
    
    return year_plans

# Add this after your existing analysis in the main function:
if len(available_majors) > 0:
    target_major = available_majors[0]
    print(f"\nAnalyzing: {target_major}")
    
    major_courses = get_major_courses(target_major, cns_df)
    print(f"Found {len(major_courses)} courses for this major")
    
    if major_courses:
        bottlenecks = analyze_bottlenecks(major_courses, prereq_dict)
        generate_bottleneck_report(target_major, major_courses, bottlenecks)
        
        # Enhanced Analysis
        print(f"\n📅 YEAR PLACEMENT CONFLICTS:")
        conflicts = analyze_year_placement_conflicts(major_courses, prereq_dict)
        if conflicts:
            for conflict in conflicts[:10]:  # Show first 10 conflicts
                print(f"   ⚠️  {conflict['issue']}")
        else:
            print("   No year placement conflicts found ✓")
        
        # Generate 4-year plan
        year_plans = generate_4_year_plan(major_courses, prereq_dict, bottlenecks)
        
        print(f"\n📋 SUGGESTED 4-YEAR PLAN:")
        for year in ['Freshman', 'Sophomore', 'Junior', 'Senior']:
            courses = year_plans[year]
            print(f"   {year}: {len(courses)} courses")
            for course in sorted(courses):
                prereqs = prereq_dict.get(course, [])
                prereq_str = f" (requires: {', '.join(prereqs)})" if prereqs else ""
                print(f"      • {course}{prereq_str}")
        
        # Create visualization
        print(f"\n🕸️  Generating network graph...")
        G = create_enhanced_network_graph(major_courses, prereq_dict, target_major)
        
        # Show detailed course information
        print(f"\n📚 COURSE DETAILS:")
        for course, years in list(major_courses.items())[:20]:  # First 20 courses
            prereqs = prereq_dict.get(course, [])
            unique_years = list(set(years))
            print(f"   {course} ({', '.join(unique_years)})")
            if prereqs:
                print(f"      Prerequisites: {', '.join(prereqs)}")