# analyze_path_depth_log.py
import mysql.connector
from modules.config import DB_CONFIG
from collections import defaultdict
import matplotlib.pyplot as plt
import numpy as np

def analyze_path_depth_log():
    """分析路径深度统计（对数坐标）"""
    print("🔍 Analyzing file path depth distribution...")
    
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Query all file paths
        cursor.execute("SELECT normalized_path, is_directory FROM file_metadata")
        results = cursor.fetchall()
        
        depth_counts = defaultdict(int)
        depth_file_counts = defaultdict(int)  # File count
        depth_dir_counts = defaultdict(int)   # Directory count
        
        for path, is_dir in results:
            # Calculate path depth (split by '/')
            path_parts = path.strip('/').split('/')
            depth = len(path_parts) - 1  # Root directory depth is 0
            
            depth_counts[depth] += 1
            if is_dir:
                depth_dir_counts[depth] += 1
            else:
                depth_file_counts[depth] += 1
        
        cursor.close()
        conn.close()
        
        # Display statistics
        print(f"\n📊 Path Depth Statistics:")
        print("-" * 80)
        print(f"{'Depth':<6} {'Total':<8} {'Files':<8} {'Dirs':<8} {'Percentage':<10} {'Cumulative':<10}")
        print("-" * 80)
        
        total_items = sum(depth_counts.values())
        sorted_depths = sorted(depth_counts.keys())
        cumulative_percentage = 0
        
        for depth in sorted_depths:
            total_at_depth = depth_counts[depth]
            files_at_depth = depth_file_counts[depth]
            dirs_at_depth = depth_dir_counts[depth]
            percentage = (total_at_depth / total_items) * 100
            cumulative_percentage += percentage
            
            print(f"{depth:<6} {total_at_depth:<8} {files_at_depth:<8} {dirs_at_depth:<8} {percentage:<9.2f}% {cumulative_percentage:<9.2f}%")
        
        print("-" * 80)
        print(f"Total: {total_items} items, Max depth: {max(sorted_depths) if sorted_depths else 0}")
        
        # Generate chart
        create_depth_chart_log(depth_file_counts, depth_dir_counts, depth_counts)
        
        # Detailed analysis
        analyze_depth_details_log(depth_counts, depth_file_counts, depth_dir_counts, total_items)
        
        return depth_counts, depth_file_counts, depth_dir_counts
        
    except Exception as e:
        print(f"❌ Analysis failed: {e}")
        return None, None, None

def create_depth_chart_log(depth_file_counts, depth_dir_counts, depth_counts):
    """Create path depth chart with log scale"""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
        
        sorted_depths = sorted(depth_counts.keys())
        depths = [str(d) for d in sorted_depths]
        files = [depth_file_counts[d] for d in sorted_depths]
        dirs = [depth_dir_counts[d] for d in sorted_depths]
        totals = [depth_counts[d] for d in sorted_depths]
        
        # Create chart
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
        
        # Subplot 1: File and directory count comparison
        x = np.arange(len(depths))
        width = 0.35
        
        ax1.bar(x - width/2, files, width, label='Files', alpha=0.8)
        ax1.bar(x + width/2, dirs, width, label='Directories', alpha=0.8)
        
        ax1.set_xlabel('Path Depth')
        ax1.set_ylabel('Count (Log Scale)')
        ax1.set_yscale('log')  # Log scale for y-axis
        ax1.set_title('File and Directory Count by Path Depth (Log Scale)')
        ax1.set_xticks(x)
        ax1.set_xticklabels(depths)
        ax1.legend()
        ax1.grid(True, alpha=0.3, which='both')
        
        # Rotate x-axis labels to avoid overlap
        plt.setp(ax1.get_xticklabels(), rotation=45, ha="right")
        
        # Subplot 2: Total count distribution (log scale)
        ax2.plot(depths, totals, marker='o', linewidth=2, markersize=6, label='Total Items')
        ax2.set_xlabel('Path Depth')
        ax2.set_ylabel('Total Count (Log Scale)')
        ax2.set_yscale('log')  # Log scale for y-axis
        ax2.set_title('Total Items by Path Depth (Log Scale)')
        ax2.grid(True, alpha=0.3, which='both')
        ax2.legend()
        
        # Rotate x-axis labels
        plt.setp(ax2.get_xticklabels(), rotation=45, ha="right")
        
        plt.tight_layout()
        plt.savefig('path_depth_analysis_log.png', dpi=300, bbox_inches='tight')
        plt.show()
        
        print(f"\n📈 Chart saved as 'path_depth_analysis_log.png'")
        
    except ImportError:
        print("\n⚠️  Matplotlib not installed, skipping chart generation")
    except Exception as e:
        print(f"\n⚠️  Chart generation failed: {e}")

def analyze_depth_details_log(depth_counts, depth_file_counts, depth_dir_counts, total_items):
    """Detailed analysis of path depth"""
    print(f"\n🔍 Detailed Analysis:")
    
    # Find statistical information of depth distribution
    sorted_depths = sorted(depth_counts.keys())
    max_depth = max(sorted_depths) if sorted_depths else 0
    min_depth = min(sorted_depths) if sorted_depths else 0
    
    print(f"📁 Min depth: {min_depth}")
    print(f"📁 Max depth: {max_depth}")
    
    # Find depth with most items
    max_items_depth = max(depth_counts.items(), key=lambda x: x[1])
    print(f"📈 Depth with most items: {max_items_depth[0]} (total {max_items_depth[1]} items)")
    
    # Calculate average depth
    weighted_sum = sum(depth * count for depth, count in depth_counts.items())
    avg_depth = weighted_sum / total_items if total_items > 0 else 0
    print(f"📊 Average depth: {avg_depth:.2f}")
    
    # Depth distribution analysis
    print(f"\n📋 Depth Distribution Analysis:")
    for depth in sorted_depths:
        count = depth_counts[depth]
        percentage = (count / total_items) * 100
        files = depth_file_counts[depth]
        dirs = depth_dir_counts[depth]
        
        if percentage > 1:  # Only show depths with more than 1% share
            print(f"   Depth {depth}: {count} items ({percentage:.1f}%) - Files: {files}, Directories: {dirs}")
    
    # Depth grouping analysis
    print(f"\n📊 Depth Grouping Analysis:")
    shallow_count = sum(depth_counts[d] for d in depth_counts if d <= 2)
    medium_count = sum(depth_counts[d] for d in depth_counts if 3 <= d <= 5)
    deep_count = sum(depth_counts[d] for d in depth_counts if d > 5)
    
    print(f"   Shallow (≤2): {shallow_count} items ({(shallow_count/total_items)*100:.1f}%)")
    print(f"   Medium (3-5): {medium_count} items ({(medium_count/total_items)*100:.1f}%)")
    print(f"   Deep (>5): {deep_count} items ({(deep_count/total_items)*100:.1f}%)")

def get_deep_paths_log(max_depth=10, limit=20):
    """Get example paths at specified depth"""
    print(f"\n🔍 Example paths at depth {max_depth} (first {limit} items):")
    
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Calculate depth and query
        query = f"""
        SELECT normalized_path, is_directory, size, extension
        FROM file_metadata
        WHERE (LENGTH(normalized_path) - LENGTH(REPLACE(normalized_path, '/', ''))) >= {max_depth}
        ORDER BY normalized_path
        LIMIT {limit}
        """
        
        cursor.execute(query)
        results = cursor.fetchall()
        
        for path, is_dir, size, ext in results:
            depth = path.count('/')
            item_type = "📁Dir" if is_dir else "📄File"
            print(f"   Depth{depth}: {item_type} {path} ({size} bytes, .{ext})")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ Failed to get deep paths: {e}")

def main():
    """Main function"""
    print("📁 Path Depth Analysis Tool (Log Scale)")
    print("=" * 80)
    
    depth_counts, depth_file_counts, depth_dir_counts = analyze_path_depth_log()
    
    if depth_counts:
        # Get example deep paths
        if depth_counts:
            max_depth = max(depth_counts.keys())
            if max_depth > 5:  # Only show deep paths when max depth > 5
                get_deep_paths_log(max_depth, 10)
    
    print(f"\n✅ Analysis completed!")

if __name__ == "__main__":
    main()