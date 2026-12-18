/** 三端共享的信封与分页形状（接口规范 §1/§3）；与后端 core/response、core/pagination 对齐。 */

/** 分页查询参数（后端 PageParams 同形）。 */
export interface PageParams {
  page?: number;
  page_size?: number;
}

/** 分页返回体：列表只给表格列，明细走详情接口（接口规范 §3）。 */
export interface PageData<T> {
  list: T[];
  total: number;
  page: number;
  page_size: number;
}
