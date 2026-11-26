works = [
    {"id": 1, "title": "终将成为你", "rating": 10.0},
    {"id": 2, "title": "安达与岛村", "rating": 9.5},
    {"id": 3, "title": "我爱艾米", "rating": 8.5}
]


def get_works():
    return works


def get_work(work_id):
    for work in works:
        if work["id"] == work_id:
            return work
    return None


if __name__ == "__main__":
    print(get_works())
    print(get_work(1))
    print(get_work(99))