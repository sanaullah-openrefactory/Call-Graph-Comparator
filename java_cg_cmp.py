import argparse
import copy
import json
import os


def parse() -> argparse.Namespace:
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    
    parser.add_argument("--input", '-i', nargs='+', type=str, required=True, help="Call graph files to compare")
    

    return parser.parse_args()

def kompare_callgraph(call_graph_a: str, call_graph_b: str) -> bool:
    def load_graph(path: str) -> dict:
        graph: dict = dict()
        with open(path, 'r') as file:
            graph = json.load(file)

        return graph
    
    def normalize_package(package: dict, modules: list) -> dict:
        _package = copy.deepcopy(package)
        if _package.get("module") >= 0:
                _package["module"] = modules[_package.get("module")]
                
        return _package
    
    def normalize_packages(packages: list, modules: list) -> set:
        normalized_packages: list = list()
        
        for each in packages:
            _each = copy.deepcopy(each)
            _each = normalize_package(_each, modules=modules)
            normalized_packages.append(_each)
        
        return {json.dumps(d, sort_keys=True) for d in normalized_packages}
    
    def normalize_function(function: dict, packages: list, modules: list) -> dict:
        _function = copy.deepcopy(function)
        if _function.get("packageIndex") >= 0:
            _function["packageIndex"] = normalize_package(
                package=packages[_function.get("packageIndex")],
                modules=modules
            )
        
        return _function
    
    def normalize_calls(calls: list, functions: list, packages: list, modules: list, file_name: str) -> set:
        normalized_calls: list = list()
        seen = set()
        duplicates = []

        for call in calls:
            _call = copy.deepcopy(call)
            caller = functions[_call.get("caller")]
            
            _caller = copy.deepcopy(caller)
            _caller = normalize_function(
                function=caller,
                packages=packages,
                modules=modules
            )
            _call["caller"] = _caller
            
            callee = functions[_call.get("callee")]
            
            _callee = copy.deepcopy(callee)
            _callee = normalize_function(
                function=callee,
                packages=packages,
                modules=modules
            )
            
            _call["callee"] = _callee
            
            normalized_calls.append(_call)

        # print(f"Total entries: {len(calls)}")
        # normalized_set = {json.dumps(d, sort_keys=True) for d in normalized_calls}
        # print(f"Total normalized entries: {len(normalized_set)}")

        for call in normalized_calls:
            json_str = json.dumps(call, sort_keys=True)
            if json_str in seen:
                duplicates.append(call)  # store the duplicate
            else:
                seen.add(json_str)
        
        with open(file_name, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "duplicate_calls_count": len(duplicates),
                    "duplicate_calls": duplicates
                },
                f,
                indent=4,
                ensure_ascii=False
            )

        return seen
            
    graph_a = load_graph(path=call_graph_a)
    graph_b = load_graph(path=call_graph_b)
    
    if graph_a.get("language") != graph_b.get("language"):
            print("Language mismatched. Are you sure?")
            return False, ""
    
    potential_files = ["module_diff.json", "package_diff.json", "call_diff.json", "duplicate_calls_a.json", "duplicate_calls_b.json"]
    for file in potential_files:
        if os.path.exists(file):
            os.remove(file)
    
    identical = True
    file_name = []

    for _, _ in zip(sorted(list(graph_a.keys())), sorted(list(graph_b.keys()))):
        # if len(graph_a.get(key_a)) != len(graph_b.get(key_b)):
        #     print(f"Length of '{key_a}' in first graph is {len(graph_a.get(key_a))}")
        #     print(f"Length of '{key_b}' in first graph is {len(graph_b.get(key_b))}")
        #     print(f"Length of '{key_a}' in first and second call graph mismatched. Are you sure?")
        #     return False, ""
        
        # check if modules are same
        modules_set_a = {json.dumps(d, sort_keys=True) for d in graph_a.get("modules", [])}
        modules_set_b = {json.dumps(d, sort_keys=True) for d in graph_b.get("modules", [])}
        
        if modules_set_a != modules_set_b:
            print("Modules mismatched. Are you sure?")
            # print(f"Extra {len(modules_set_a - modules_set_b)} modules in first call graph: {modules_set_a - modules_set_b}")
            # print(f"Extra {len(modules_set_b - modules_set_a)} modules in second call graph: {modules_set_b - modules_set_a}")
            
            extra_in_a = list(modules_set_a - modules_set_b)
            extra_in_b = list(modules_set_b - modules_set_a)

            output = {
                "extra_in_first_call_graph_modules_count": len(extra_in_a),
                "extra_in_first_call_graph_modules": [json.loads(item) for item in extra_in_a],
                "extra_in_second_call_graph_modules_count": len(extra_in_b),
                "extra_in_second_call_graph_modules": [json.loads(item) for item in extra_in_b],
            }

            file_name.append("module_diff.json")
            with open(file_name[0], "w", encoding="utf-8") as f:
                json.dump(output, f, indent=4, ensure_ascii=False)
                
            identical = False

        # check if the packages are same
        normalized_packages_a: set = normalize_packages(graph_a.get("packages"), graph_a.get("modules"))
        normalized_packages_b: set = normalize_packages(graph_b.get("packages"), graph_b.get("modules"))
        
        if normalized_packages_a != normalized_packages_b:
            print("Packages mismatched. Are you sure?")
            # print(f"Extra {len(normalized_packages_a - normalized_packages_b)} packages in first call graph: {normalized_packages_a - normalized_packages_b}")
            # print(f"Extra {len(normalized_packages_b - normalized_packages_a)} packages in second call graph: {normalized_packages_b - normalized_packages_a}")
            
            diff_a = list(normalized_packages_a - normalized_packages_b)
            diff_b = list(normalized_packages_b - normalized_packages_a)

            output = {
                "extra_in_first_call_graph_count": len(diff_a),
                "extra_in_first_call_graph": [json.loads(item) for item in diff_a],
                "extra_in_second_call_graph_count": len(diff_b),
                "extra_in_second_call_graph": [json.loads(item) for item in diff_b]
            }

            file_name.append("package_diff.json")
            with open(file_name[-1], "w", encoding="utf-8") as f:
                json.dump(output, f, indent=4, ensure_ascii=False)

            identical = False

        print("Total calls in a", len(graph_a.get("calls")))
        print("Total calls in b", len(graph_b.get("calls")))

        print("normalizing graph a")
        normalize_calls_a: set = normalize_calls(
            calls=graph_a.get("calls"),
            functions=graph_a.get("functions"),
            packages=graph_a.get("packages"),
            modules=graph_a.get("modules"),
            file_name="duplicate_calls_a.json"
        )
        print("normalizing graph a")
        normalize_calls_b: set = normalize_calls(
            calls=graph_b.get("calls"),
            functions=graph_b.get("functions"),
            packages=graph_b.get("packages"),
            modules=graph_b.get("modules"),
            file_name="duplicate_calls_b.json"
        )
        
        print("Total calls in a after normalization", len(normalize_calls_a))
        print("Total calls in b after normalization", len(normalize_calls_b))

        if normalize_calls_a != normalize_calls_b:
            print("Calls mismatched. Are you sure?")
            # print(f"Extra {len(normalize_calls_a - normalize_calls_b)} calls in first call graph: {normalize_calls_a - normalize_calls_b}")
            # print(f"Extra {len(normalize_calls_b - normalize_calls_a)} calls in second call graph: {normalize_calls_b - normalize_calls_a}")
            extra_in_first = list(normalize_calls_a - normalize_calls_b)
            extra_in_second = list(normalize_calls_b - normalize_calls_a)

            output = {
                "extra_calls_in_first_call_graph_count": len(extra_in_first),
                "extra_calls_in_first_call_graph": [json.loads(item) for item in extra_in_first],
                "extra_calls_in_second_call_graph_count": len(extra_in_second),
                "extra_calls_in_second_call_graph": [json.loads(item) for item in extra_in_second]
            }

            file_name.append("call_diff.json")
            with open(file_name[-1], "w", encoding="utf-8") as f:
                json.dump(output, f, indent=4, ensure_ascii=False)
                
            identical = False
        
        return identical, file_name
        
if __name__ == '__main__':
    parser = parse()
    
    files = parser.input
    
    if len(files) != 2:
        raise Exception("Pass exactly 2 call graph. No more or less")
    
    is_compare, file_name = kompare_callgraph(files[0], files[1])

    if is_compare:
        print("Call graphs are identical")
    else:
        print(f"Call graphs are different.")
        if file_name:
            print(f"See {file_name} file for the difference")